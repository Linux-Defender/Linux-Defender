//! Signal-aware context setup for long-running headless operations.
//!
//! Desktop contexts deliberately do not use this guard. It is for standalone
//! command processes that must turn termination signals into cooperative job
//! cancellation.

use std::{
    sync::{
        atomic::{AtomicBool, AtomicI32, Ordering},
        Arc,
    },
    thread::{self, JoinHandle},
};

use signal_hook::{
    consts::signal::{SIGHUP, SIGINT, SIGTERM},
    iterator::{Handle, Signals},
};

use crate::{AppResult, Context};

/// Exit code the CLI documents for a scan that was cancelled.
const CANCELLED_EXIT_CODE: i32 = 130;

/// Owns a headless context and its scoped termination-signal listener.
///
/// The interrupt latch is installed on the context before signal registration.
/// `Context::job` observes that latch while holding its job registry lock, so a
/// signal delivered before or during job registration cannot be lost.
pub struct HeadlessContext {
    context: Context,
    signal_handle: Handle,
    /// The signal that asked this process to stop, if any.
    ///
    /// A scan stopped by `kill` or by a closed terminal was previously left
    /// running and reported as a normal exit; the caller now reports it as a
    /// cancellation.
    stop_signal: Arc<AtomicI32>,
    signal_worker: Option<JoinHandle<()>>,
}

impl HeadlessContext {
    /// Creates a context that cooperatively cancels all of its jobs when the
    /// process is interrupted (Ctrl+C), terminated (`kill`), or loses its
    /// terminal.
    pub fn new() -> AppResult<Self> {
        let latch = Arc::new(AtomicBool::new(false));
        let stop_signal = Arc::new(AtomicI32::new(0));
        let context = Context::new()?.with_interrupt_latch(Arc::clone(&latch));
        let mut signals = Signals::new([SIGINT, SIGTERM, SIGHUP])
            .map_err(|error| format!("cannot register termination signal handler: {error}"))?;
        let signal_handle = signals.handle();
        let signal_context = context.clone();
        let received = Arc::clone(&stop_signal);
        let signal_worker = thread::Builder::new()
            .name("linux-defender-headless-signals".to_owned())
            .spawn(move || {
                for signal in signals.forever() {
                    received.store(signal, Ordering::Release);
                    latch.store(true, Ordering::Release);
                    signal_context.cancel_all();
                }
            })
            .map_err(|error| format!("cannot start termination signal handler: {error}"))?;

        Ok(Self {
            context,
            signal_handle,
            stop_signal,
            signal_worker: Some(signal_worker),
        })
    }

    /// The cancellation exit code when a termination signal asked this process
    /// to stop, so a script can tell "stopped" from "finished clean".
    pub fn signal_exit_code(&self) -> Option<i32> {
        let signal = self.stop_signal.load(Ordering::Acquire);
        (signal != 0).then_some(CANCELLED_EXIT_CODE)
    }

    /// Returns the guarded context for the duration of this value's lifetime.
    pub fn context(&self) -> &Context {
        &self.context
    }
}

impl Drop for HeadlessContext {
    fn drop(&mut self) {
        self.signal_handle.close();
        if let Some(worker) = self.signal_worker.take() {
            let _ = worker.join();
        }
    }
}
