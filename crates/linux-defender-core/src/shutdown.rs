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
/// Rehearse the countdown and the power-off request without powering off.
pub const DRY_RUN_KEY: &str = "shutdown_dry_run";

/// How long the user gets to cancel a requested shutdown.
pub const COUNTDOWN: std::time::Duration = std::time::Duration::from_secs(60);

/// Whether the scan that just finished satisfies the user's shutdown policy.
///
/// `verdict` is the scan status and `threats` its infected count; both come from
/// the result that was just recorded, never from the user's settings. `per_run`
/// is the scan screen's own checkbox: `Some(true)` is explicit consent for this
/// one scan (even when the standing policy only covers scheduled scans),
/// `Some(false)` is an explicit refusal, and `None` follows the settings.
pub fn requested(
    settings: &Value,
    scheduled: bool,
    verdict: &str,
    threats: u64,
    per_run: Option<bool>,
) -> bool {
    let consented = if scheduled {
        enabled(settings, SETTINGS_KEY)
    } else {
        match per_run {
            Some(choice) => choice,
            None => enabled(settings, SETTINGS_KEY) && enabled(settings, MANUAL_KEY),
        }
    };
    if !consented {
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

/// Reads the threat count a recorded result must carry before any shutdown.
fn recorded_threats(aggregate: &Value) -> Option<u64> {
    aggregate.get("infected_count").and_then(Value::as_u64)
}

/// Whether this build should rehearse a shutdown instead of performing one.
pub fn dry_run(settings: &Value) -> bool {
    enabled(settings, DRY_RUN_KEY)
}

/// Called once a scan result has been recorded; asks for the power-off the
/// user's settings allow and returns whether the countdown was requested.
///
/// A machine that is about to power off must not do it silently, so this only
/// announces the request: the graphical app shows a cancellable countdown and
/// calls [`power_off`] when the user lets it run out. Nothing here decides to
/// shut down on its own, which is what makes an unattended scan safe.
pub fn after_scan(ctx: &crate::Context, aggregate: &Value, per_run: Option<bool>) -> bool {
    let settings = ctx.settings().unwrap_or(Value::Null);
    let scheduled = aggregate
        .get("scheduled")
        .and_then(Value::as_bool)
        .unwrap_or(false);
    let verdict = aggregate
        .get("status")
        .and_then(Value::as_str)
        .unwrap_or("");
    // A settled result must carry its count. Treat a missing or malformed
    // count as unsafe rather than as zero: a partial "infected" result must
    // never power the machine off.
    let Some(threats) = recorded_threats(aggregate) else {
        return false;
    };
    if !requested(&settings, scheduled, verdict, threats, per_run) {
        return false;
    }
    if ctx.interrupted() {
        return false;
    }
    ctx.emit(
        "shutdown-requested",
        serde_json::json!({
            "reason": "scan-complete",
            "verdict": verdict,
            "scheduled": scheduled,
            "threshold_seconds": COUNTDOWN.as_secs(),
            "dry_run": dry_run(&settings),
        }),
    );
    true
}

/// Power the machine off after the user let the countdown run out.
///
/// Gated behind the `host-power-off` build feature: a plain development build
/// logs the request and stays up. Every shipped package recipe enables the
/// feature explicitly, so the visible countdown does what it says.
pub fn power_off(ctx: &crate::Context) -> crate::AppResult<Vec<&'static str>> {
    let command = host_power_off_command();
    if dry_run(&ctx.settings().unwrap_or(Value::Null)) {
        let _ = crate::logs::write_debug(
            ctx,
            "INFO",
            "shutdown",
            &format!("dry run: {} / logind were not used", command.join(" ")),
        );
        return Ok(command);
    }
    run_power_off(ctx, command)
}

/// Dispatch shutdown operations for the renderer.
///
/// Only `power_off` is routable: it runs after the user let the visible
/// countdown finish, and the core re-checks the build feature and the dry-run
/// preference so the countdown cannot bypass either.
pub fn dispatch(ctx: &crate::Context, action: &str, _args: Value) -> crate::AppResult<Value> {
    match action {
        "power_off" => {
            let command = power_off(ctx)?;
            Ok(serde_json::json!({
                "command": command,
                "dry_run": dry_run(&ctx.settings().unwrap_or(Value::Null)),
            }))
        }
        _ => Err(format!("Unknown shutdown action: {action}")),
    }
}

#[cfg(feature = "host-power-off")]
fn run_power_off(
    ctx: &crate::Context,
    command: Vec<&'static str>,
) -> crate::AppResult<Vec<&'static str>> {
    // logind first: it is the session's own authority and the only route that
    // reaches the host from inside the Flatpak sandbox.
    match logind_power_off() {
        Ok(()) => {
            let _ = crate::logs::write_debug(
                ctx,
                "INFO",
                "shutdown",
                "logind accepted the power-off request",
            );
            return Ok(vec!["org.freedesktop.login1", "PowerOff"]);
        }
        Err(refusal) => {
            let _ = crate::logs::write_debug(
                ctx,
                "WARNING",
                "shutdown",
                &format!("logind refused the power-off request: {refusal:?}"),
            );
            // A host without a system bus still has the plain command.
            if !matches!(refusal, Refusal::Unavailable(_)) {
                return Err(format!("logind refused the power-off request: {refusal:?}"));
            }
        }
    }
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
            "shutdown requested; this build has no host-power-off feature, so {} / logind were not used",
            command.join(" ")
        ),
    );
    Ok(command)
}

/// The command that powers the machine off when no system bus is reachable.
///
/// `systemctl` performs an orderly shutdown on a systemd host; `loginctl` and then
/// `poweroff` cover systems without it. The program is always spawned directly
/// from this allowlist and never through a shell.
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

/// What logind told us about powering off, in terms the UI can translate.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Refusal {
    /// logind wants a password, which nobody can give an unattended scan.
    AuthenticationRequired,
    /// logind says power-off is not possible or not permitted here.
    NotAllowed,
    /// logind could not be reached or answered with an error.
    Unavailable(String),
}

/// logind may power off without asking anybody.
pub const POWER_OFF_ALLOWED: &str = "yes";
/// logind would ask for authentication before powering off.
pub const POWER_OFF_AUTHENTICATION: &str = "challenge";

/// Maps logind's `CanPowerOff` answer onto a refusal.
///
/// Asking up front matters: a machine that would want a password must say so
/// before an overnight scan, not after it.
pub fn check_power_off_answer(answer: &str) -> Result<(), Refusal> {
    match answer {
        POWER_OFF_ALLOWED => Ok(()),
        POWER_OFF_AUTHENTICATION => Err(Refusal::AuthenticationRequired),
        _ => Err(Refusal::NotAllowed),
    }
}

fn refusal_from(error: &zbus5::Error) -> Refusal {
    if let zbus5::Error::MethodError(name, _, _) = error {
        // Both mean "this needs a password": access denied outright, or the
        // interactive authorization prompt logind raises for a challenge.
        if matches!(
            name.as_str(),
            "org.freedesktop.DBus.Error.AccessDenied"
                | "org.freedesktop.DBus.Error.InteractiveAuthorizationRequired"
        ) {
            return Refusal::AuthenticationRequired;
        }
    }
    Refusal::Unavailable(crate::common::sanitize_line(&error.to_string()))
}

/// A connection to logind on the system bus.
///
/// The system bus is the only way to power off from inside the Flatpak sandbox,
/// where spawning `systemctl` cannot reach the host.
fn login1() -> Result<zbus5::blocking::Proxy<'static>, Refusal> {
    let connection = zbus5::blocking::Connection::system()
        .map_err(|error| Refusal::Unavailable(crate::common::sanitize_line(&error.to_string())))?;
    zbus5::blocking::Proxy::new(
        &connection,
        "org.freedesktop.login1",
        "/org/freedesktop/login1",
        "org.freedesktop.login1.Manager",
    )
    .map_err(|error| refusal_from(&error))
}

/// Asks logind whether this session may power off without a password prompt.
pub fn can_power_off() -> Result<(), Refusal> {
    let proxy = login1()?;
    let answer: String = proxy
        .call("CanPowerOff", &())
        .map_err(|error| refusal_from(&error))?;
    check_power_off_answer(&answer)
}

/// Asks logind to power off.
///
/// `interactive` is always false: an unattended run must never sit waiting on a
/// password prompt, so a challenge is reported as a refusal instead.
pub fn logind_power_off() -> Result<(), Refusal> {
    let proxy = login1()?;
    proxy
        .call("PowerOff", &(false,))
        .map_err(|error| refusal_from(&error))
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn nothing_shuts_down_unless_the_user_asked_for_it() {
        let off = json!({});
        assert!(!requested(&off, true, "clean", 0, None));
        // A missing key is off, not on.
        assert!(!requested(
            &json!({"shutdown_after_scan": "true"}),
            true,
            "clean",
            0,
            None
        ));
        assert!(!requested(
            &json!({"shutdown_after_scan": false}),
            true,
            "clean",
            0,
            None
        ));
        assert!(requested(
            &json!({"shutdown_after_scan": true}),
            true,
            "clean",
            0,
            None
        ));
    }

    #[test]
    fn manual_scans_need_their_own_consent() {
        let scheduled_only = json!({"shutdown_after_scan": true});
        assert!(requested(&scheduled_only, true, "clean", 0, None));
        assert!(!requested(&scheduled_only, false, "clean", 0, None));
        let both = json!({"shutdown_after_scan": true, "shutdown_after_manual_scan": true});
        assert!(requested(&both, false, "clean", 0, None));
        assert!(requested(&both, true, "clean", 0, None));
    }

    #[test]
    fn an_unsettled_scan_never_powers_off() {
        let on = json!({"shutdown_after_scan": true, "shutdown_after_manual_scan": true});
        // Not a verdict: the scan did not really finish its work.
        for verdict in ["cancelled", "error", "skipped", "", "unknown"] {
            assert!(
                !requested(&on, true, verdict, 0, None),
                "verdict {verdict:?} must not shut down"
            );
        }
        assert!(requested(&on, true, "clean", 0, None));
    }

    #[test]
    fn a_result_without_a_threat_count_stays_awake() {
        // `after_scan` requires an explicit count before it can consent, so a
        // partial or older aggregate cannot be mistaken for "nothing found".
        for aggregate in [
            json!({"status": "clean"}),
            json!({"status": "infected"}),
            json!({"status": "clean", "infected_count": "0"}),
            json!({"status": "clean", "infected_count": -1}),
            json!({"status": "clean", "infected_count": null}),
        ] {
            assert_eq!(
                recorded_threats(&aggregate),
                None,
                "{aggregate} must not produce a count"
            );
        }
        assert_eq!(recorded_threats(&json!({"infected_count": 0})), Some(0));
        assert_eq!(recorded_threats(&json!({"infected_count": 3})), Some(3));
    }

    #[test]
    fn an_unreviewed_infection_keeps_the_machine_awake() {
        let on = json!({"shutdown_after_scan": true});
        assert!(!requested(&on, true, "infected", 1, None));
        assert!(!requested(&on, true, "infected", 12, None));
        // The same settled verdict with nothing found is fine.
        assert!(requested(&on, true, "clean", 0, None));
    }

    #[test]
    fn an_empty_or_corrupted_settings_file_stays_awake() {
        // `Value::Null` is what an unreadable settings file degrades to.
        assert!(!requested(&Value::Null, true, "clean", 0, None));
        assert!(!requested(&json!([1, 2, 3]), true, "clean", 0, None));
        assert!(!requested(
            &json!({"shutdown_after_scan": null}),
            true,
            "clean",
            0,
            None
        ));
        assert!(!requested(
            &json!({"shutdown_after_scan": 1}),
            true,
            "clean",
            0,
            None
        ));
    }

    #[test]
    fn the_per_run_checkbox_is_its_own_consent() {
        let off = json!({});
        // Checked on this run: shut down even though the standing policy only
        // covers scheduled scans (or is off).
        assert!(requested(&off, false, "clean", 0, Some(true)));
        // Unchecked on this run overrides an enabled manual policy.
        let manual = json!({"shutdown_after_scan": true, "shutdown_after_manual_scan": true});
        assert!(!requested(&manual, false, "clean", 0, Some(false)));
        // A scheduled scan is governed by its setting, never by the screen.
        assert!(!requested(&off, true, "clean", 0, Some(true)));
        let scheduled = json!({"shutdown_after_scan": true});
        assert!(requested(&scheduled, true, "clean", 0, Some(false)));
        // Either way an unsettled or infected scan stays awake.
        assert!(!requested(&off, false, "error", 0, Some(true)));
        assert!(!requested(&off, false, "infected", 2, Some(true)));
    }

    #[test]
    fn the_dry_run_switch_never_powers_off() {
        assert!(!dry_run(&json!({})));
        assert!(!dry_run(&json!({"shutdown_dry_run": "true"})));
        assert!(dry_run(&json!({"shutdown_dry_run": true})));
    }

    #[test]
    fn the_countdown_is_long_enough_to_cancel() {
        // A user who walked away from an overnight scan should still be able to
        // stop an unexpected shutdown, so the window is never a token second.
        assert!(COUNTDOWN.as_secs() >= 30);
    }

    #[test]
    fn loginds_answer_decides_without_guessing() {
        assert_eq!(check_power_off_answer("yes"), Ok(()));
        // Anything other than a plain "yes" keeps the machine on.
        assert_eq!(
            check_power_off_answer("challenge"),
            Err(Refusal::AuthenticationRequired)
        );
        for answer in ["no", "na", "", "YES", "yes "] {
            assert!(
                check_power_off_answer(answer).is_err(),
                "logind answer {answer:?} must not be read as permission"
            );
        }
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
