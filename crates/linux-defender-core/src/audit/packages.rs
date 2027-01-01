//! Administrator-authorized installation of the fixed set of security tools
//! the audit and Components page can offer. The target is an allowlisted key;
//! the package manager and package names come only from the core host plan,
//! and no shell is involved.

use super::{text, tr, Context};
use crate::common::{sanitize_line, watched_host_command};
use crate::host_probe::run_bounded_command;
use crate::AppResult;
use serde_json::{json, Value};
use std::time::Duration;

// Package downloads can legitimately take minutes on a slow connection.
const INSTALL_TIMEOUT: Duration = Duration::from_secs(900);
const OUTPUT_LIMIT: usize = 64 * 1024;
const ALLOWED_TARGETS: [&str; 15] = [
    "clamav",
    "clamscan",
    "freshclam",
    "clamd",
    "clamdscan",
    "clamonacc",
    "sigtool",
    "clamsubmit",
    "clamconf",
    "clamdtop",
    "intrusion_prevention",
    "lynis",
    "chkrootkit",
    "rkhunter",
    "net-tools",
];

pub(super) fn dispatch(ctx: &Context, args: &Value) -> AppResult<Value> {
    let target = args
        .get("target")
        .and_then(Value::as_str)
        .filter(|target| ALLOWED_TARGETS.contains(target))
        .ok_or_else(|| "audit.install_target requires an allowlisted target".to_owned())?;
    let Some(pkexec) = crate::host::trusted_host_binary("pkexec") else {
        return Err(tr(
            ctx,
            tr!("Administrator authorization for installing packages is unavailable."),
        ));
    };
    let Some(distro) = crate::host::distro() else {
        return Err(tr(
            ctx,
            tr!("No automatic installer is available for this system. Copy the setup command instead."),
        ));
    };
    let Some(plan) = crate::host::install_plan(distro, target) else {
        return Err(tr(
            ctx,
            tr!("No automatic installer is available for this system. Copy the setup command instead."),
        ));
    };
    let Some(program) = crate::host::trusted_host_binary(plan.program) else {
        return Err(tr(
            ctx,
            tr!("The package manager was not found at a trusted system path."),
        ));
    };
    let mut arguments = vec!["--disable-internal-agent".to_owned(), program];
    arguments.extend(plan.args.iter().cloned());
    let command = watched_host_command(&pkexec, &arguments);
    let output =
        run_bounded_command(command, Some(INSTALL_TIMEOUT), OUTPUT_LIMIT).map_err(|_| {
            tr(
                ctx,
                tr!("The package install request could not be started."),
            )
        })?;
    if output.timed_out {
        return Err(tr(ctx, tr!("The package install request timed out.")));
    }
    let code = output.status.and_then(|status| status.code());
    match code {
        Some(126) => Ok(json!({"ok": false, "cancelled": true})),
        Some(127) => Err(tr(
            ctx,
            tr!("Administrator authorization for installing packages was denied or unavailable."),
        )),
        Some(0) => Ok(json!({
            "ok": true,
            "cancelled": false,
            "reboot_required": plan.needs_reboot,
            "target": target,
        })),
        Some(code) => {
            let stderr = String::from_utf8_lossy(&output.stderr);
            let detail = sanitize_line(stderr.trim().lines().next().unwrap_or_default());
            if detail.is_empty() {
                Err(text(
                    ctx,
                    tr!("Could not install the requested packages (exit {code})"),
                    &[("{code}", code.to_string())],
                ))
            } else {
                Err(text(
                    ctx,
                    tr!("Could not install the requested packages: {detail}"),
                    &[("{detail}", detail)],
                ))
            }
        }
        None => Err(tr(
            ctx,
            tr!("The package install request returned incomplete or invalid output."),
        )),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::common::Paths;

    fn context() -> (tempfile::TempDir, Context) {
        let temp = tempfile::TempDir::new().unwrap();
        let ctx = Context::with_paths(Paths {
            home: temp.path().join("home"),
            config_dir: temp.path().join("config"),
            data_dir: temp.path().join("data"),
        })
        .unwrap();
        (temp, ctx)
    }

    #[test]
    fn rejects_targets_outside_the_allowlist_before_any_command() {
        let (_temp, ctx) = context();
        for target in ["../../etc/passwd", "bash", "sshd", "", "clamav; reboot"] {
            let error = dispatch(&ctx, &json!({"target": target})).unwrap_err();
            assert!(error.contains("allowlisted target"), "{error}");
        }
        let error = dispatch(&ctx, &json!({})).unwrap_err();
        assert!(error.contains("allowlisted target"), "{error}");
    }

    #[test]
    fn every_allowed_install_target_has_a_host_plan() {
        // Keep the dispatcher allowlist in lockstep with the host plans and
        // the audit rows that set install_target.
        for target in ALLOWED_TARGETS {
            assert!(
                crate::host::install_plan(crate::host::Distro::Debian, target).is_some(),
                "missing host install plan for {target}"
            );
        }
        assert!(ALLOWED_TARGETS.contains(&"net-tools"));
        for target in ["clamonacc", "sigtool", "clamsubmit", "clamconf", "clamdtop"] {
            assert!(
                ALLOWED_TARGETS.contains(&target),
                "missing install allowlist entry for {target}"
            );
        }
    }
}
