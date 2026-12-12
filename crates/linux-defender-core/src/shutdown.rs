//! Opt-in shutdown after an unattended scan finishes (upstream ClamUI #216).
//!
//! The scenario is an overnight full scan: the user wants the machine to power
//! off when the scan is done instead of staying awake until morning. Because
//! this powers off a computer, every step is deliberately conservative:
//!
//! - off unless the user turned it on, and manual scans do not count unless the
//!   user also said they do;
//! - only after a *settled* verdict: a cancelled, errored or incomplete scan
//!   never shuts anything down;
//! - never while an infection is still sitting unreviewed in the result, so an
//!   unattended scan cannot hide what it found by powering the machine off;
//! - the command is a fixed allowlist, never text taken from a config file or a
//!   scan result, and it runs without a shell.

use serde_json::Value;

pub const SETTINGS_KEY: &str = "shutdown_after_scan";
pub const MANUAL_KEY: &str = "shutdown_after_manual_scan";

/// How long the user gets to cancel a requested shutdown.
pub const COUNTDOWN: std::time::Duration = std::time::Duration::from_secs(60);

/// Whether the scan that just finished satisfies the user's shutdown policy.
///
/// `verdict` is the scan status and `threats` its infected count; both come from
/// the result that was just recorded, never from the user's settings.
pub fn requested(settings: &Value, scheduled: bool, verdict: &str, threats: u64) -> bool {
    if !enabled(settings, SETTINGS_KEY) {
        return false;
    }
    if !scheduled && !enabled(settings, MANUAL_KEY) {
        return false;
    }
    // Only a scan that reached a verdict tells us the machine is free to leave.
    let settled = verdict == "clean" || verdict == "infected";
    if !settled {
        return false;
    }
    // Pending threats must stay reviewable: stay awake so the user can see them.
    threats == 0
}

fn enabled(settings: &Value, key: &str) -> bool {
    settings.get(key).and_then(Value::as_bool).unwrap_or(false)
}

/// Called once a scan result has been recorded; asks for the power-off the
/// user's settings allow.
///
/// A machine that is about to power off must not do it silently, so this only
/// announces the request: the graphical app shows a cancellable countdown and
/// calls [`power_off`] when the user lets it run out. Nothing here decides to
/// shut down on its own, which is what makes an unattended scan safe.
pub fn after_scan(ctx: &crate::Context, aggregate: &Value) {
    let settings = ctx.settings().unwrap_or(Value::Null);
    let scheduled = aggregate
        .get("scheduled")
        .and_then(Value::as_bool)
        .unwrap_or(false);
    let verdict = aggregate
        .get("status")
        .and_then(Value::as_str)
        .unwrap_or("");
    let threats = aggregate
        .get("infected_count")
        .and_then(Value::as_u64)
        .unwrap_or(0);
    if !requested(&settings, scheduled, verdict, threats) {
        return;
    }
    if ctx.interrupted() {
        return;
    }
    ctx.emit(
        "shutdown-requested",
        serde_json::json!({
            "reason": "scan-complete",
            "verdict": verdict,
            "scheduled": scheduled,
            "threshold_seconds": COUNTDOWN.as_secs(),
        }),
    );
}

/// Power the machine off after the user let the countdown run out.
///
/// Gated behind the `host-power-off` build feature: a standard build logs the
/// request and stays up, so distributing the app can never power off a user's
/// machine unless the build explicitly opts in.
pub fn power_off(ctx: &crate::Context) -> crate::AppResult<Vec<&'static str>> {
    let command = host_power_off_command();
    run_power_off(ctx, command)
}

#[cfg(feature = "host-power-off")]
fn run_power_off(
    ctx: &crate::Context,
    command: Vec<&'static str>,
) -> crate::AppResult<Vec<&'static str>> {
    let (program, args) = (command[0], &command[1..]);
    let args: Vec<String> = args.iter().map(|arg| (*arg).to_owned()).collect();
    let status = crate::common::host_command(program, &args)
        .status()
        .map_err(|error| format!("{program} could not be started: {error}"))?;
    if !status.success() {
        return Err(format!("{program} exited with {status}"));
    }
    let _ = crate::logs::write_debug(
        ctx,
        "INFO",
        "shutdown",
        &format!("{program} {args:?} succeeded"),
    );
    Ok(command)
}

#[cfg(not(feature = "host-power-off"))]
fn run_power_off(
    ctx: &crate::Context,
    command: Vec<&'static str>,
) -> crate::AppResult<Vec<&'static str>> {
    let _ = crate::logs::write_debug(
        ctx,
        "INFO",
        "shutdown",
        &format!(
            "shutdown requested; this build has no host-power-off feature, so {} was not run",
            command.join(" ")
        ),
    );
    Ok(command)
}

/// The command that powers the machine off, resolved from a fixed allowlist.
///
/// `systemctl` is preferred on a systemd host because it performs an orderly
/// shutdown (services, unmounting, logs). `loginctl` and then `poweroff` cover
/// non-systemd systems. The program is returned as a flat argument vector and is
/// always spawned directly, never through a shell.
pub fn power_off_command(systemd: bool, logind: bool) -> Vec<&'static str> {
    if systemd {
        vec!["systemctl", "poweroff"]
    } else if logind {
        vec!["loginctl", "poweroff"]
    } else {
        vec!["poweroff"]
    }
}

/// Detect which power-off program this host actually offers.
pub fn host_power_off_command() -> Vec<&'static str> {
    let systemd = std::path::Path::new("/run/systemd/system").is_dir();
    // `loginctl` is only useful when nobody else owns the shutdown.
    let logind = !systemd && std::path::Path::new("/run/systemd/seats").is_dir();
    power_off_command(systemd, logind)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn nothing_shuts_down_unless_the_user_asked_for_it() {
        let off = json!({});
        assert!(!requested(&off, true, "clean", 0));
        // A missing key is off, not on.
        assert!(!requested(
            &json!({"shutdown_after_scan": "true"}),
            true,
            "clean",
            0
        ));
        assert!(!requested(
            &json!({"shutdown_after_scan": false}),
            true,
            "clean",
            0
        ));
        assert!(requested(
            &json!({"shutdown_after_scan": true}),
            true,
            "clean",
            0
        ));
    }

    #[test]
    fn manual_scans_need_their_own_consent() {
        let scheduled_only = json!({"shutdown_after_scan": true});
        assert!(requested(&scheduled_only, true, "clean", 0));
        assert!(!requested(&scheduled_only, false, "clean", 0));
        let both = json!({"shutdown_after_scan": true, "shutdown_after_manual_scan": true});
        assert!(requested(&both, false, "clean", 0));
        assert!(requested(&both, true, "clean", 0));
    }

    #[test]
    fn an_unsettled_scan_never_powers_off() {
        let on = json!({"shutdown_after_scan": true, "shutdown_after_manual_scan": true});
        // Not a verdict: the scan did not really finish its work.
        for verdict in ["cancelled", "error", "skipped", "", "unknown"] {
            assert!(
                !requested(&on, true, verdict, 0),
                "verdict {verdict:?} must not shut down"
            );
        }
        assert!(requested(&on, true, "clean", 0));
    }

    #[test]
    fn an_unreviewed_infection_keeps_the_machine_awake() {
        let on = json!({"shutdown_after_scan": true});
        assert!(!requested(&on, true, "infected", 1));
        assert!(!requested(&on, true, "infected", 12));
        // The same settled verdict with nothing found is fine.
        assert!(requested(&on, true, "clean", 0));
    }

    #[test]
    fn an_empty_or_corrupted_settings_file_stays_awake() {
        // `Value::Null` is what an unreadable settings file degrades to.
        assert!(!requested(&Value::Null, true, "clean", 0));
        assert!(!requested(&json!([1, 2, 3]), true, "clean", 0));
        assert!(!requested(
            &json!({"shutdown_after_scan": null}),
            true,
            "clean",
            0
        ));
        assert!(!requested(
            &json!({"shutdown_after_scan": 1}),
            true,
            "clean",
            0
        ));
    }

    #[test]
    fn the_countdown_is_long_enough_to_cancel() {
        // A user who walked away from an overnight scan should still be able to
        // stop an unexpected shutdown, so the window is never a token second.
        assert!(COUNTDOWN.as_secs() >= 30);
    }

    #[test]
    fn the_command_is_an_allowlisted_program() {
        assert_eq!(power_off_command(true, true), vec!["systemctl", "poweroff"]);
        assert_eq!(power_off_command(false, true), vec!["loginctl", "poweroff"]);
        assert_eq!(power_off_command(false, false), vec!["poweroff"]);
        // Every branch names a real program and never embeds shell syntax.
        for argv in [
            power_off_command(true, true),
            power_off_command(false, true),
            power_off_command(false, false),
        ] {
            assert!(!argv.is_empty());
            assert!(argv
                .iter()
                .all(|part| !part.contains([';', '|', '$', '`', '\n'])));
        }
    }
}
