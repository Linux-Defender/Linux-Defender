// The default settings object in settings.rs is one `json!` literal that
// outgrows the default macro recursion limit.
#![recursion_limit = "256"]

pub type AppResult<T> = Result<T, String>;
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

pub mod appearance;
pub mod audit;
mod autostart;
pub mod clamav;
pub mod cli;
pub mod common;
pub mod config;
pub mod credentials;
pub mod credits;
pub mod headless;
pub mod host;
mod host_probe;
pub mod i18n;
pub mod logs;
mod net;
pub mod network;
pub mod platform;
pub mod portmaster;
pub mod privileged;
pub mod profiles;
pub mod quarantine;
pub mod scan_parser;
pub mod scanner;
pub mod scheduler;
pub(crate) mod secrets;
pub mod settings;
pub mod shutdown;
pub mod threat;
pub mod updater;
pub mod urlhaus;
pub mod urlscan;
pub mod virustotal;
#[cfg(feature = "yara")]
pub mod yara;
#[cfg(not(feature = "yara"))]
#[path = "yara_unavailable.rs"]
pub mod yara;

pub use common::{Context, Event, Job, Paths};
use serde_json::Value;

/// Routes only documented Linux Defender operations. It intentionally exposes no generic
/// process, filesystem, database, or shell execution primitive.
pub fn dispatch(ctx: &Context, operation: &str, args: Value) -> AppResult<Value> {
    let (domain, action) = operation
        .split_once('.')
        .filter(|(_, action)| !action.is_empty())
        .ok_or_else(|| format!("invalid operation: {operation}"))?;
    match domain {
        // Settings and log operations are deliberately excluded: diagnostic
        // writes read settings and write logs, so instrumenting either would
        // recurse through this boundary.
        "appearance" => appearance::dispatch(ctx, action, args),
        "settings" => settings::dispatch(ctx, action, args),
        "app" => instrument(ctx, "app", action, || credits::dispatch(ctx, action, args)),
        "logs" => logs::dispatch(ctx, action, args),
        "clamav" => instrument(ctx, "clamav", action, || {
            clamav::dispatch(ctx, action, args)
        }),
        "profiles" => instrument(ctx, "profiles", action, || {
            profiles::dispatch(ctx, action, args)
        }),
        "scanner" => instrument(ctx, "scanner", action, || {
            scanner::dispatch(ctx, action, args)
        }),
        "updater" => instrument(ctx, "updater", action, || {
            updater::dispatch(ctx, action, args)
        }),
        "components" => instrument(ctx, "components", action, || {
            host::dispatch(ctx, action, args)
        }),
        "quarantine" => instrument(ctx, "quarantine", action, || {
            quarantine::dispatch(ctx, action, args)
        }),
        "virustotal" => instrument(ctx, "virustotal", action, || {
            virustotal::dispatch(ctx, action, args)
        }),
        "urlscan" => instrument(ctx, "urlscan", action, || {
            urlscan::dispatch(ctx, action, args)
        }),
        "urlhaus" => instrument(ctx, "urlhaus", action, || {
            urlhaus::dispatch(ctx, action, args)
        }),
        "audit" => instrument(ctx, "audit", action, || audit::dispatch(ctx, action, args)),
        "network" => instrument(ctx, "network", action, || {
            network::dispatch(ctx, action, args)
        }),
        "config" => instrument(ctx, "config", action, || {
            config::dispatch(ctx, action, args)
        }),
        "scheduler" => instrument(ctx, "scheduler", action, || {
            scheduler::dispatch(ctx, action, args)
        }),
        "platform" => instrument(ctx, "platform", action, || {
            platform::dispatch(ctx, action, args)
        }),
        "i18n" => instrument(ctx, "i18n", action, || i18n::dispatch(ctx, action, args)),
        "yara" => instrument(ctx, "yara", action, || yara::dispatch(ctx, action, args)),
        "shutdown" => instrument(ctx, "shutdown", action, || {
            shutdown::dispatch(ctx, action, args)
        }),
        "privileged" => instrument(ctx, "privileged", action, || {
            privileged::dispatch(ctx, action, args)
        }),
        _ => Err(format!("unsupported operation domain: {domain}")),
    }
}

/// Emits privacy-safe lifecycle diagnostics around real backend operations.
/// The writer's failures are intentionally isolated from the user operation.
fn instrument(
    ctx: &Context,
    domain: &'static str,
    action: &str,
    operation: impl FnOnce() -> AppResult<Value>,
) -> AppResult<Value> {
    let operation_name = format!("{domain}.{action}");
    let started = std::time::Instant::now();
    let _ = logs::write_debug(
        ctx,
        "INFO",
        "linux-defender-core.dispatch",
        &format!("{operation_name} operation started"),
    );
    match operation() {
        Ok(result) => {
            let _ = logs::write_debug(
                ctx,
                "INFO",
                "linux-defender-core.dispatch",
                &format!(
                    "{operation_name} operation completed in {} ms",
                    started.elapsed().as_millis()
                ),
            );
            Ok(result)
        }
        Err(error) => {
            let _ = logs::write_debug(
                ctx,
                "ERROR",
                "linux-defender-core.dispatch",
                &format!(
                    "{operation_name} operation failed after {} ms: {error}",
                    started.elapsed().as_millis()
                ),
            );
            Err(error)
        }
    }
}
