//! Explicit start/stop controls for the intrusion-prevention services the
//! audit reports. Only fixed unit names and actions are accepted; the request
//! is an unprivileged read of one `systemctl` command, never a shell string.

use super::{text, tr, Context};
use crate::common::{sanitize_line, watched_host_command};
use crate::host_probe::run_bounded_command;
use crate::AppResult;
use serde_json::{json, Value};
use std::time::Duration;

const AUTH_TIMEOUT: Duration = Duration::from_secs(120);
const OUTPUT_LIMIT: usize = 64 * 1024;
const ALLOWED_SERVICES: [&str; 3] = ["fail2ban", "crowdsec", "clamd"];
const ALLOWED_ACTIONS: [&str; 2] = ["start", "stop"];

pub(super) fn dispatch(ctx: &Context, args: &Value) -> AppResult<Value> {
    let service = args
        .get("service")
        .and_then(Value::as_str)
        .filter(|service| ALLOWED_SERVICES.contains(service))
        .ok_or_else(|| "audit.service_action requires an allowlisted service".to_owned())?;
    let action = args
        .get("action")
        .and_then(Value::as_str)
        .filter(|action| ALLOWED_ACTIONS.contains(action))
        .ok_or_else(|| "audit.service_action requires an allowlisted action".to_owned())?;

    let unit = match service {
        "clamd" => crate::host::clamd_service_unit()
            .ok_or_else(|| tr(ctx, tr!("The ClamAV daemon service is not installed.")))?,
        _ => service,
    };
    let Some(pkexec) = crate::host::trusted_host_binary("pkexec") else {
        return Err(tr(
            ctx,
            tr!("Administrator authorization for changing service state is unavailable."),
        ));
    };
    let Some(systemctl) = crate::host::trusted_host_binary("systemctl") else {
        return Err(tr(
            ctx,
            tr!("The system service manager was not found at a trusted system path."),
        ));
    };

    let arguments = [
        "--disable-internal-agent".to_owned(),
        systemctl,
        action.to_owned(),
        unit.to_owned(),
    ];
    let command = watched_host_command(&pkexec, &arguments);
    let output = run_bounded_command(command, Some(AUTH_TIMEOUT), OUTPUT_LIMIT)
        .map_err(|_| tr(ctx, tr!("The service request could not be started.")))?;
    if output.timed_out {
        return Err(tr(ctx, tr!("The service request timed out.")));
    }
    let code = output.status.and_then(|status| status.code());
    match code {
        Some(126) => Ok(json!({"ok": false, "cancelled": true})),
        Some(127) => Err(tr(
            ctx,
            tr!(
                "Administrator authorization for changing service state was denied or unavailable."
            ),
        )),
        Some(0) => Ok(json!({"ok": true, "cancelled": false})),
        Some(code) => {
            let stderr = String::from_utf8_lossy(&output.stderr);
            let detail = sanitize_line(stderr.trim().lines().next().unwrap_or_default());
            if detail.is_empty() {
                Err(text(
                    ctx,
                    tr!("Could not change the {service} service (exit {code})"),
                    &[
                        ("{service}", service.to_owned()),
                        ("{code}", code.to_string()),
                    ],
                ))
            } else {
                Err(text(
                    ctx,
                    tr!("Could not change the {service} service: {detail}"),
                    &[("{service}", service.to_owned()), ("{detail}", detail)],
                ))
            }
        }
        None => Err(tr(
            ctx,
            tr!("The service request returned incomplete or invalid output."),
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
    fn rejects_services_and_actions_outside_the_allowlist_before_any_command() {
        let (_temp, ctx) = context();
        let error = dispatch(&ctx, &json!({"service": "sshd", "action": "stop"})).unwrap_err();
        assert!(error.contains("allowlisted service"), "{error}");
        let error =
            dispatch(&ctx, &json!({"service": "fail2ban", "action": "restart"})).unwrap_err();
        assert!(error.contains("allowlisted action"), "{error}");
        let error = dispatch(&ctx, &json!({"service": "clamd", "action": "restart"})).unwrap_err();
        assert!(error.contains("allowlisted action"), "{error}");
        let error = dispatch(&ctx, &json!({})).unwrap_err();
        assert!(error.contains("allowlisted service"), "{error}");
    }
}
