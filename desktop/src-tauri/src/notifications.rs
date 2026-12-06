use linux_defender_core::{
    common::{path_from_wire, sanitize_line, Context},
    i18n::{translate, translate_plural},
};
use serde_json::Value;
use std::sync::atomic::{AtomicI32, Ordering};
use tauri::AppHandle;
use tauri_plugin_notification::NotificationExt;

pub struct Notifications {
    next_native_id: AtomicI32,
}

impl Notifications {
    pub fn new() -> Self {
        Self {
            next_native_id: AtomicI32::new(1),
        }
    }

    pub fn dispatch(&self, ctx: &Context, app: &AppHandle, event: &str, data: &Value) {
        let Some((_id, title, body, action, device_only)) = notification_for(ctx, event, data)
        else {
            return;
        };
        let settings = match ctx.settings() {
            Ok(value) => value,
            Err(_) => return,
        };
        if !settings
            .get("notifications_enabled")
            .and_then(Value::as_bool)
            .unwrap_or(true)
        {
            return;
        }
        if device_only
            && !settings
                .get("device_auto_scan_notify")
                .and_then(Value::as_bool)
                .unwrap_or(true)
        {
            return;
        }
        let native_id = self.next_native_id.fetch_add(1, Ordering::Relaxed);
        let identity = notification_identity(event, data);
        let _ = app
            .notification()
            .builder()
            .id(native_id)
            .title(title)
            .body(body)
            .action_type_id(action)
            .extra("linux-defender-action", action)
            .extra("linux-defender-identity", identity)
            .show();
    }
}

fn notification_identity(event: &str, data: &Value) -> Value {
    let result = data.get("result").unwrap_or(data);
    let mut identity = serde_json::Map::new();
    identity.insert("event".into(), Value::String(event.to_owned()));
    if let Some(id) = data
        .get("id")
        .or_else(|| result.get("id"))
        .and_then(Value::as_str)
    {
        identity.insert("id".into(), Value::String(id.to_owned()));
    }
    Value::Object(identity)
}

fn trn(ctx: &Context, singular: &str, plural: &str, count: u64) -> String {
    translate_plural(ctx, singular, plural, count)
}

fn notification_for(
    ctx: &Context,
    event: &str,
    data: &Value,
) -> Option<(&'static str, String, String, &'static str, bool)> {
    let tr = |message| translate(ctx, message);
    match event {
        "scan-complete" => {
            let result = data.get("result").unwrap_or(data);
            let status = result
                .get("status")
                .and_then(Value::as_str)
                .unwrap_or("error");
            let (title, body) = match status {
                "clean" => (tr("Scan Complete"), tr("No threats found")),
                "infected" => (tr("Threats Detected!"), String::new()),
                "cancelled" => (tr("Scan Cancelled"), String::new()),
                _ => (
                    tr("Scan Error"),
                    // Host process text is untrusted: sanitize before showing it
                    // in a native notification, as the persistence path does.
                    linux_defender_core::logs::redact(&linux_defender_core::common::sanitize_line(
                        result
                            .get("error_message")
                            .and_then(Value::as_str)
                            .unwrap_or_default(),
                    )),
                ),
            };
            let device_only = data
                .get("id")
                .and_then(Value::as_str)
                .unwrap_or_default()
                .starts_with("device:");
            Some(("scan-complete", title, body, "show-scan", device_only))
        }
        "update-complete" => {
            let result = data.get("result").unwrap_or(data);
            let status = result
                .get("status")
                .and_then(Value::as_str)
                .unwrap_or("error");
            let method = result
                .get("update_method")
                .and_then(Value::as_str)
                .unwrap_or("manual");
            let count = result
                .get("databases_updated")
                .and_then(Value::as_u64)
                .unwrap_or(0);
            let (title, body) = match (status, method, count) {
                ("success", "service_signal", _) => (
                    tr("Database Update Requested"),
                    tr("Freshclam service was signalled to check for updates"),
                ),
                ("success", _, updated) if updated > 0 => (
                    tr("Database Updated"),
                    trn(
                        ctx,
                        "{count} virus database was updated",
                        "{count} virus databases were updated",
                        updated,
                    )
                    .replace("{count}", &updated.to_string()),
                ),
                ("up_to_date", _, _) => (
                    tr("Database Up to Date"),
                    tr("Virus definitions are already current"),
                ),
                ("cancelled", _, _) => (
                    tr("Database Update Cancelled"),
                    linux_defender_core::logs::redact(&linux_defender_core::common::sanitize_line(
                        result
                            .get("error_message")
                            .and_then(Value::as_str)
                            .unwrap_or_default(),
                    )),
                ),
                _ => (
                    tr("Database Update Failed"),
                    linux_defender_core::logs::redact(&linux_defender_core::common::sanitize_line(
                        result
                            .get("error_message")
                            .and_then(Value::as_str)
                            .unwrap_or_default(),
                    )),
                ),
            };
            Some(("update-complete", title, body, "show-update", false))
        }
        "virustotal-complete" => {
            let result = data.get("result").unwrap_or(data);
            let count = |key| result.get(key).and_then(Value::as_u64).unwrap_or(0);
            let (detections, total) = (count("detections"), count("total_engines"));
            let title = match result.get("status").and_then(Value::as_str)? {
                "clean" => tr("VirusTotal: Clean scan"),
                "detected" if detections > 0 && total > 0 => {
                    tr("VirusTotal: {detections}/{total} engines detected threats")
                        .replace("{detections}", &detections.to_string())
                        .replace("{total}", &total.to_string())
                }
                "detected" => tr("VirusTotal: Threats detected"),
                "pending" => tr("VirusTotal: Analysis pending"),
                "rate_limited" => tr("VirusTotal: Rate limit exceeded"),
                "file_too_large" => tr("VirusTotal: File too large for upload"),
                "error" => tr("VirusTotal: Scan error"),
                // Unknown files wait for the upload consent in the open dialog.
                _ => return None,
            };
            let file_name = result
                .get("file_path")
                .and_then(Value::as_str)
                .and_then(|wire| path_from_wire(wire).ok())
                .and_then(|path| {
                    path.file_name()
                        .map(|name| sanitize_line(&name.to_string_lossy()))
                });
            let message = result
                .get("error_message")
                .and_then(Value::as_str)
                .map(sanitize_line);
            let body = file_name
                .into_iter()
                .chain(message)
                .filter(|line| !line.trim().is_empty())
                .collect::<Vec<_>>()
                .join("\n");
            Some(("virustotal-scan-complete", title, body, "show-scan", false))
        }
        "device-scan-start" => Some((
            "device-scan-started",
            tr("Scanning Device"),
            String::new(),
            "show-scan",
            true,
        )),
        "device-scan-complete" => Some((
            "device-scan-complete",
            tr("Device Scan Complete"),
            String::new(),
            "show-scan",
            true,
        )),
        _ => None,
    }
}
#[cfg(test)]
mod tests {
    use super::notification_for;
    use linux_defender_core::common::{Context, Paths};
    use serde_json::json;

    fn context() -> (tempfile::TempDir, Context) {
        let temp = tempfile::tempdir().unwrap();
        let ctx = Context::with_paths(Paths {
            home: temp.path().to_owned(),
            config_dir: temp.path().join("config"),
            data_dir: temp.path().join("data"),
        })
        .unwrap();
        ctx.update_settings(json!({"language": "en"})).unwrap();
        (temp, ctx)
    }

    #[test]
    fn virustotal_notifies_only_with_the_actual_analysis_outcome() {
        let (_temp, ctx) = context();
        for (status, expected) in [
            ("not_found", None),
            ("pending", Some("VirusTotal: Analysis pending")),
            ("clean", Some("VirusTotal: Clean scan")),
            ("detected", Some("VirusTotal: Threats detected")),
            ("error", Some("VirusTotal: Scan error")),
        ] {
            let data = json!({"result": {"status": status}});
            let title = notification_for(&ctx, "virustotal-complete", &data)
                .map(|(_, title, _, _, _)| title);
            assert_eq!(title.as_deref(), expected, "status: {status}");
        }
    }

    #[test]
    fn virustotal_notification_names_the_file_and_its_result() {
        let (_temp, ctx) = context();
        let detected = json!({"id": "vt-1", "result": {
            "status": "detected",
            "file_path": "/home/user/Downloads/setup.exe",
            "detections": 3,
            "total_engines": 70,
            "error_message": null,
        }});
        let (_, title, body, _, _) =
            notification_for(&ctx, "virustotal-complete", &detected).unwrap();
        assert_eq!(title, "VirusTotal: 3/70 engines detected threats");
        assert_eq!(body, "setup.exe");

        let clean = json!({"result": {"status": "clean", "file_path": "/tmp/report.pdf"}});
        let (_, title, body, _, _) = notification_for(&ctx, "virustotal-complete", &clean).unwrap();
        assert_eq!(title, "VirusTotal: Clean scan");
        assert_eq!(body, "report.pdf");

        // A file URI is decoded first, so encoded separators never leak a directory.
        let uri = json!({"result": {"status": "clean", "file_path": "file:///home/user/secret%2Fmy%20report.pdf"}});
        let (_, _, body, _, _) = notification_for(&ctx, "virustotal-complete", &uri).unwrap();
        assert_eq!(body, "my report.pdf");

        let failed = json!({"result": {
            "status": "error",
            "file_path": "/tmp/report.pdf",
            "error_message": "Request failed",
        }});
        let (_, title, body, _, _) =
            notification_for(&ctx, "virustotal-complete", &failed).unwrap();
        assert_eq!(title, "VirusTotal: Scan error");
        assert_eq!(body, "report.pdf\nRequest failed");
    }
}
