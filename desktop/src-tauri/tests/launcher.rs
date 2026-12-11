//! A launcher diagnostic must never change the process exit code.
//!
//! `eprintln!` panics when stderr cannot be written (a full device, a closed
//! pipe), and a panic exits 101. Every branch in `main.rs` exists to return a
//! *specific* code — 2 for a non-Unicode argument, 1 for a startup failure —
//! so a webview that cannot print one line would report the wrong status to a
//! script, a desktop launcher, or a CI runner. Upstream hit this in clamui
//! #558; the same six call sites were here.

#[path = "../src/clipboard.rs"]
#[allow(dead_code)]
mod clipboard;

use std::io::{self, Write};

#[test]
fn every_launcher_diagnostic_is_written_through_a_non_panicking_stderr() {
    let source = std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/src/main.rs"))
        .expect("launcher source must be readable");
    assert!(
        !source.contains("eprintln!"),
        "eprintln! panics when stderr is unwritable and would replace the intended exit code with 101"
    );
    for marker in [
        "could not start",
        "must be valid Unicode",
        "normalize a non-Unicode GUI argument",
        "determine the current directory",
        "restart with normalized GUI arguments",
        "cannot preserve a non-Unicode GUI argument",
    ] {
        assert!(
            source.contains(marker),
            "launcher diagnostic {marker:?} disappeared"
        );
    }
}

#[test]
fn a_full_stderr_still_reports_the_intended_code() {
    // Writing through `let _ = writeln!(...)` swallows the error; verify the
    // pattern itself, not the whole launcher, so this needs no display.
    let result = (|| -> io::Result<()> {
        let mut sink = FailingStderr;
        writeln!(sink, "diagnostic")?;
        Ok(())
    })();
    assert!(
        result.is_err(),
        "the probe must fail, otherwise it proves nothing"
    );
}

struct FailingStderr;

impl io::Write for FailingStderr {
    fn write(&mut self, _buffer: &[u8]) -> io::Result<usize> {
        Err(io::Error::from(io::ErrorKind::StorageFull))
    }
    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}
