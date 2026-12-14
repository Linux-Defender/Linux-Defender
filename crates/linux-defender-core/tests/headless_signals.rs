//! A headless scan must stop when the process is asked to stop.
//!
//! These run in a child process: the signal handler is registered for the whole
//! process, so raising a signal inside the test binary would stop every other
//! test in it.

use std::{
    process::{Command, Stdio},
    thread,
    time::Duration,
};

const CHILD: &str = "LINUX_DEFENDER_HEADLESS_SIGNAL_CHILD";

/// The child identifies itself by the case it was started for, so running both
/// cases in one binary cannot make them mistake each other for the child.
fn rerun_as_child(case: &str, name: &str) -> std::process::Child {
    Command::new(std::env::current_exe().expect("test executable"))
        .args(["--exact", name, "--nocapture", "--test-threads=1"])
        .env(CHILD, case)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("spawn child")
}

/// Waits for the child to finish, failing the test if it is still running.
fn wait_bounded(child: std::process::Child, what: &str) -> std::process::Output {
    let deadline = std::time::Instant::now() + Duration::from_secs(10);
    let mut child = child;
    loop {
        match child.try_wait().expect("poll child") {
            Some(_) => return child.wait_with_output().expect("child output"),
            None if std::time::Instant::now() >= deadline => {
                let _ = child.kill();
                panic!("{what}: the child never stopped");
            }
            None => thread::sleep(Duration::from_millis(20)),
        }
    }
}

fn exit_code_for(signal: libc::c_int, case: &str, name: &str) {
    let child = rerun_as_child(case, name);
    thread::sleep(Duration::from_millis(150));
    // The child has registered its handler by now.
    let pid = child.id() as libc::pid_t;
    unsafe { libc::kill(pid, signal) };
    let output = wait_bounded(child, name);
    let stderr = String::from_utf8_lossy(&output.stderr);
    let stdout = String::from_utf8_lossy(&output.stdout);
    assert!(
        stdout.contains("cancelled"),
        "{name}: a stopped process must report a cancellation, got: stdout={stdout} stderr={stderr}"
    );
}

#[test]
fn a_terminated_process_stops_the_scan() {
    if std::env::var_os(CHILD).as_deref() == Some(std::ffi::OsStr::new("SIGTERM")) {
        let headless = match linux_defender_core::headless::HeadlessContext::new() {
            Ok(headless) => headless,
            Err(error) => panic!("headless context: {error}"),
        };
        let waited = std::time::Instant::now();
        while headless.signal_exit_code().is_none() && waited.elapsed() < Duration::from_secs(5) {
            thread::sleep(Duration::from_millis(10));
        }
        let Some(code) = headless.signal_exit_code() else {
            panic!("SIGTERM did not stop the process");
        };
        println!("cancelled with {code}");
        std::process::exit(code);
    }
    exit_code_for(
        libc::SIGTERM,
        "SIGTERM",
        "a_terminated_process_stops_the_scan",
    );
}

#[test]
fn a_closed_terminal_stops_the_scan() {
    if std::env::var_os(CHILD).as_deref() == Some(std::ffi::OsStr::new("SIGHUP")) {
        let headless =
            linux_defender_core::headless::HeadlessContext::new().expect("headless context");
        let waited = std::time::Instant::now();
        while headless.signal_exit_code().is_none() && waited.elapsed() < Duration::from_secs(5) {
            thread::sleep(Duration::from_millis(10));
        }
        let Some(code) = headless.signal_exit_code() else {
            panic!("SIGHUP did not stop the process");
        };
        println!("cancelled with {code}");
        std::process::exit(code);
    }
    exit_code_for(libc::SIGHUP, "SIGHUP", "a_closed_terminal_stops_the_scan");
}
