use crate::{
    common::{atomic_write, Paths},
    secrets, AppResult,
};
use fs2::FileExt;
use serde_json::{json, Value};
use std::{
    collections::HashSet,
    fs::{self, OpenOptions},
    io::{ErrorKind, Read},
    os::unix::fs::{OpenOptionsExt, PermissionsExt},
    path::Path,
};

const SETTINGS_FILE: &str = "settings.json";
const SETTINGS_LOCK_FILE: &str = ".settings.lock";
const SECRET_SETTING_KEYS: &[&str] = &[
    "virustotal_api_key",
    "urlscan_api_key",
    "urlhaus_auth_key",
    "portmaster_api_token",
];
/// Configuration paths are written by `config.save` only after the selected
/// file has been read and validated. Accepting them through the generic
/// settings patch would let the renderer point config detection at any file
/// and then read it back through `config.load`.
const CONFIG_PATH_SETTING_KEYS: &[&str] = &[
    "clamd_conf_path",
    "freshclam_conf_path",
    "clamd_conf_target",
    "freshclam_conf_target",
];
const DEFAULT_UPDATE_INACTIVITY_TIMEOUT_MINUTES: u64 = 10;
const UPDATE_INACTIVITY_TIMEOUT_KEY: &str = "update_inactivity_timeout_minutes";

pub(crate) fn update_inactivity_timeout_minutes(settings: &Value) -> u64 {
    settings
        .get(UPDATE_INACTIVITY_TIMEOUT_KEY)
        .and_then(Value::as_u64)
        .filter(|minutes| (1..=1440).contains(minutes))
        .unwrap_or(DEFAULT_UPDATE_INACTIVITY_TIMEOUT_MINUTES)
}

const VIRUSTOTAL_REQUESTS_PER_MINUTE_KEY: &str = "virustotal_requests_per_minute";
const VIRUSTOTAL_REQUESTS_PER_DAY_KEY: &str = "virustotal_requests_per_day";
const DEFAULT_VIRUSTOTAL_REQUESTS_PER_MINUTE: u64 = 4;
const DEFAULT_VIRUSTOTAL_REQUESTS_PER_DAY: u64 = 500;
const MAX_VIRUSTOTAL_REQUESTS_PER_MINUTE: u64 = 10_000;
const MAX_VIRUSTOTAL_REQUESTS_PER_DAY: u64 = 10_000_000;

/// The configured VirusTotal request budget as (per minute, per day). Zero
/// means no local limit; invalid values fall back to the free tier.
pub(crate) fn virustotal_rate_limits(settings: &Value) -> (u64, u64) {
    let limit = |key: &str, max: u64, default: u64| {
        settings
            .get(key)
            .and_then(Value::as_u64)
            .filter(|value| *value <= max)
            .unwrap_or(default)
    };
    (
        limit(
            VIRUSTOTAL_REQUESTS_PER_MINUTE_KEY,
            MAX_VIRUSTOTAL_REQUESTS_PER_MINUTE,
            DEFAULT_VIRUSTOTAL_REQUESTS_PER_MINUTE,
        ),
        limit(
            VIRUSTOTAL_REQUESTS_PER_DAY_KEY,
            MAX_VIRUSTOTAL_REQUESTS_PER_DAY,
            DEFAULT_VIRUSTOTAL_REQUESTS_PER_DAY,
        ),
    )
}

pub fn dispatch(ctx: &crate::common::Context, action: &str, args: Value) -> AppResult<Value> {
    match action {
        "get" => Ok(frontend_settings(ctx.settings()?)),
        "update" => {
            let mut patch = args
                .as_object()
                .cloned()
                .ok_or_else(|| "settings update must be a JSON object".to_owned())?;
            if CONFIG_PATH_SETTING_KEYS
                .iter()
                .any(|key| patch.contains_key(*key))
            {
                return Err(
                    "Configuration paths must be saved through the configuration page".into(),
                );
            }
            for key in SECRET_SETTING_KEYS {
                patch.remove(*key);
            }
            if let Some(value) = patch.get(crate::autostart::SETTING_KEY) {
                if !value.is_boolean() {
                    return Err("launch_at_login must be true or false".into());
                }
            }
            let launch_at_login = patch
                .get(crate::autostart::SETTING_KEY)
                .and_then(Value::as_bool);
            let previous_launch_at_login = ctx
                .settings()?
                .get(crate::autostart::SETTING_KEY)
                .and_then(Value::as_bool)
                .unwrap_or(false);
            let fallback_key = crate::credentials::PLAINTEXT_FALLBACK_SETTING;
            let was_allowed = ctx
                .settings()?
                .get(fallback_key)
                .and_then(Value::as_bool)
                .unwrap_or(false);
            let updated = ctx.update_settings(Value::Object(patch))?;
            if let Some(enabled) = launch_at_login {
                if let Err(error) = crate::autostart::apply(enabled) {
                    let mut revert = serde_json::Map::new();
                    revert.insert(
                        crate::autostart::SETTING_KEY.to_owned(),
                        Value::Bool(previous_launch_at_login),
                    );
                    let _ = ctx.update_settings(Value::Object(revert));
                    return Err(format!(
                        "Unable to update the login start preference: {error}"
                    ));
                }
            }
            // Derive the new state from what was actually persisted, and fail
            // closed on null/non-boolean values so disabling the fallback can
            // never leave plaintext secrets in settings.json.
            let now_allowed = updated
                .get(fallback_key)
                .and_then(Value::as_bool)
                .unwrap_or(false);
            // Purge whenever the persisted state disallows plaintext, not
            // only on an observed true->false transition: a crash between
            // the write and a previous purge could otherwise leave secrets.
            let _ = was_allowed;
            if !now_allowed {
                // Turning the fallback off must not leave plaintext secrets
                // behind in settings.json or keep returning them to callers.
                let mut purge = serde_json::Map::new();
                for key in SECRET_SETTING_KEYS {
                    purge.insert((*key).to_owned(), Value::Null);
                }
                let _ = ctx.update_settings(Value::Object(purge))?;
                return Ok(frontend_settings(ctx.settings()?));
            }
            Ok(frontend_settings(updated))
        }
        _ => Err(format!("unsupported settings action: {action}")),
    }
}

pub(crate) fn read(paths: &Paths) -> AppResult<Value> {
    with_settings_lock(paths, || {
        let (settings, normalized) = read_unlocked(paths)?;
        if normalized {
            write_unlocked(paths, &settings)?;
        }
        Ok(settings)
    })
}

pub(crate) fn update(paths: &Paths, patch: Value) -> AppResult<Value> {
    let patch = patch
        .as_object()
        .ok_or_else(|| "settings update must be a JSON object".to_owned())?;
    with_settings_lock(paths, || {
        let (mut settings, _) = read_unlocked(paths)?;
        let object = settings
            .as_object_mut()
            .ok_or_else(|| "settings storage is not an object".to_owned())?;
        for (key, value) in patch {
            object.insert(key.clone(), value.clone());
        }
        normalize_settings(&mut settings);
        write_unlocked(paths, &settings)?;
        Ok(settings)
    })
}

pub fn frontend_settings(mut settings: Value) -> Value {
    if let Some(object) = settings.as_object_mut() {
        for key in SECRET_SETTING_KEYS {
            object.remove(*key);
        }
    }
    settings
}

/// Every supported setting, so a fresh install starts with a complete and
/// documented settings file.
///
/// Built as an explicit map rather than one long `json!` literal: the literal
/// exceeded the macro's recursion limit once the list grew, and a crate-wide
/// limit bump would also hide real recursion problems elsewhere.
pub fn default_settings() -> Value {
    let entries: [(&str, Value); 47] = [
        ("language", Value::String("auto".into())),
        ("appearance_theme", Value::String("system".into())),
        // Opt-in: the Guardian green keeps the app and site identical. Turning
        // this on follows the desktop accent instead, including on "system".
        ("appearance_system_accent", Value::Bool(false)),
        ("notifications_enabled", Value::Bool(true)),
        ("minimize_to_tray", Value::Bool(false)),
        ("start_minimized", Value::Bool(false)),
        ("close_behavior", Value::Null),
        ("quarantine_directory", Value::String("".into())),
        ("scheduled_scans_enabled", Value::Bool(false)),
        ("schedule_frequency", Value::String("weekly".into())),
        ("schedule_time", Value::String("02:00".into())),
        ("schedule_targets", json!([])),
        ("schedule_skip_on_battery", Value::Bool(true)),
        ("schedule_auto_quarantine", Value::Bool(false)),
        // Opt-in, off by default: power the machine off once an unattended scan
        // settles. Never fires while an infection is still unreviewed.
        ("shutdown_after_scan", Value::Bool(false)),
        ("shutdown_after_manual_scan", Value::Bool(false)),
        ("schedule_day_of_week", Value::from(0)),
        ("schedule_day_of_month", Value::from(1)),
        ("exclusion_patterns", default_exclusion_patterns()),
        ("scan_backend", Value::String("auto".into())),
        ("yara_rules_directory", Value::String("".into())),
        ("daemon_socket_path", Value::String("".into())),
        ("clamd_conf_path", Value::String("".into())),
        ("freshclam_conf_path", Value::String("".into())),
        (
            "update_inactivity_timeout_minutes",
            Value::from(DEFAULT_UPDATE_INACTIVITY_TIMEOUT_MINUTES),
        ),
        ("clamd_size_limit_unit_migration_done", Value::Bool(false)),
        (
            "privileged_helper_prompt_skipped_version",
            Value::String("".into()),
        ),
        ("virustotal_api_key", Value::Null),
        ("urlscan_api_key", Value::Null),
        ("allow_plaintext_api_key_fallback", Value::Bool(false)),
        (
            "virustotal_remember_no_key_action",
            Value::String("none".into()),
        ),
        // Opt-in: after a scan, check only file hashes at VirusTotal. Default
        // off because it discloses hashes to a third party.
        ("virustotal_auto_hash_check", Value::Bool(false)),
        ("audit_limited_scan", Value::Bool(false)),
        (
            "urlscan_remember_no_key_action",
            Value::String("none".into()),
        ),
        ("debug_log_level", Value::String("WARNING".into())),
        ("debug_log_max_size_mb", Value::from(5)),
        ("debug_log_max_files", Value::from(3)),
        ("show_live_progress", Value::Bool(true)),
        ("device_auto_scan_enabled", Value::Bool(false)),
        ("device_auto_scan_types", json!(["removable", "external"])),
        ("device_auto_scan_notify", Value::Bool(true)),
        ("device_auto_scan_max_size_gb", Value::from(32)),
        ("device_auto_scan_delay_seconds", Value::from(3)),
        ("device_auto_scan_auto_quarantine", Value::Bool(false)),
        ("device_auto_scan_skip_on_battery", Value::Bool(true)),
        // Optional second engine (upstream ClamUI #655): off by default and
        // bounded to YARA Forge rule packages selected in Preferences.
        ("yara_enabled", Value::Bool(false)),
        ("yara_tier", Value::String("core".into())),
    ];
    let mut settings: serde_json::Map<String, Value> = entries
        .into_iter()
        .map(|(key, value)| (key.to_owned(), value))
        .collect();
    // Derived values that depend on other defaults rather than a fixed literal.
    for (key, value) in [
        ("use_system_titlebar", Value::Bool(true)),
        ("launch_at_login", Value::Bool(false)),
        (
            "virustotal_requests_per_minute",
            Value::from(DEFAULT_VIRUSTOTAL_REQUESTS_PER_MINUTE),
        ),
        (
            "virustotal_requests_per_day",
            Value::from(DEFAULT_VIRUSTOTAL_REQUESTS_PER_DAY),
        ),
    ] {
        settings.insert(key.to_owned(), value);
    }
    Value::Object(settings)
}

pub fn default_exclusion_patterns() -> Value {
    json!([
        {"pattern": "node_modules", "type": "directory", "enabled": true},
        {"pattern": ".git", "type": "directory", "enabled": true},
        {"pattern": ".venv", "type": "directory", "enabled": true},
        {"pattern": "build", "type": "directory", "enabled": true},
        {"pattern": "dist", "type": "directory", "enabled": true},
        {"pattern": "__pycache__", "type": "directory", "enabled": true}
    ])
}

pub fn normalize_exclusion_patterns(exclusions: Option<&Value>) -> Value {
    let Some(exclusions) = exclusions.and_then(Value::as_array) else {
        return default_exclusion_patterns();
    };
    let presets = default_exclusion_patterns()
        .as_array()
        .expect("preset exclusions are an array")
        .clone();
    let preset_names: HashSet<&str> = presets
        .iter()
        .filter_map(|value| value.get("pattern").and_then(Value::as_str))
        .collect();
    let mut normalized = Vec::new();
    let mut seen = HashSet::new();

    for item in exclusions {
        let (pattern, kind, enabled) = match item {
            Value::String(pattern) if !pattern.is_empty() => {
                let kind = if Path::new(pattern).is_absolute() {
                    "file"
                } else {
                    "pattern"
                };
                (pattern.as_str(), kind, true)
            }
            Value::Object(object) => {
                let Some(pattern) = object
                    .get("pattern")
                    .and_then(Value::as_str)
                    .filter(|pattern| !pattern.is_empty())
                else {
                    continue;
                };
                let kind = object
                    .get("type")
                    .and_then(Value::as_str)
                    .filter(|kind| matches!(*kind, "directory" | "file" | "pattern"))
                    .unwrap_or_else(|| {
                        if Path::new(pattern).is_absolute() {
                            "file"
                        } else {
                            "pattern"
                        }
                    });
                let enabled = object
                    .get("enabled")
                    .and_then(Value::as_bool)
                    .unwrap_or(true);
                (pattern, kind, enabled)
            }
            _ => continue,
        };
        if !seen.insert(pattern.to_owned()) {
            continue;
        }
        if preset_names.contains(pattern) {
            normalized.push(json!({"pattern": pattern, "type": "directory", "enabled": enabled}));
        } else {
            normalized.push(json!({"pattern": pattern, "type": kind, "enabled": enabled}));
        }
    }

    for preset in presets {
        let pattern = preset
            .get("pattern")
            .and_then(Value::as_str)
            .expect("preset pattern");
        if !seen.contains(pattern) {
            normalized.push(preset);
        }
    }
    Value::Array(normalized)
}

fn read_settings_bytes(path: &Path) -> std::io::Result<Vec<u8>> {
    let mut file = OpenOptions::new()
        .read(true)
        // Settings live in a user-owned directory, but a same-user symlink must
        // not redirect a settings read into another file.
        .custom_flags(libc::O_NOFOLLOW)
        .open(path)?;
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes)?;
    Ok(bytes)
}

fn read_unlocked(paths: &Paths) -> AppResult<(Value, bool)> {
    let settings_path = paths.config_dir.join(SETTINGS_FILE);
    let loaded = match read_settings_bytes(&settings_path) {
        Ok(contents) => match serde_json::from_slice::<Value>(&contents) {
            Ok(value) if value.is_object() => value,
            Ok(_) | Err(_) => {
                backup_corrupted_file(&settings_path)?;
                return Ok((default_settings(), false));
            }
        },
        Err(error) if error.kind() == ErrorKind::NotFound => {
            return Ok((default_settings(), false))
        }
        Err(error) => {
            return Err(format!(
                "failed to read {}: {error}",
                settings_path.display()
            ))
        }
    };
    let mut merged = default_settings();
    merged
        .as_object_mut()
        .expect("defaults are an object")
        .extend(match loaded {
            Value::Object(map) => map,
            _ => serde_json::Map::new(),
        });
    open_secrets(&mut merged);
    let before = merged.get("exclusion_patterns").cloned();
    let timeout_before = merged.get(UPDATE_INACTIVITY_TIMEOUT_KEY).cloned();
    let virustotal_limits_before = (
        merged.get(VIRUSTOTAL_REQUESTS_PER_MINUTE_KEY).cloned(),
        merged.get(VIRUSTOTAL_REQUESTS_PER_DAY_KEY).cloned(),
    );
    normalize_settings(&mut merged);
    let normalized = before.as_ref() != merged.get("exclusion_patterns")
        || timeout_before.as_ref() != merged.get(UPDATE_INACTIVITY_TIMEOUT_KEY)
        || virustotal_limits_before
            != (
                merged.get(VIRUSTOTAL_REQUESTS_PER_MINUTE_KEY).cloned(),
                merged.get(VIRUSTOTAL_REQUESTS_PER_DAY_KEY).cloned(),
            );
    Ok((merged, normalized))
}

/// Replaces each sealed setting with its plaintext so the rest of the core
/// keeps seeing ordinary strings.
///
/// A value that cannot be opened (no machine identity, or sealed for another
/// machine) is dropped instead of being surfaced as ciphertext: the user is
/// then asked for the credential again rather than silently failing to
/// authenticate with something unreadable.
fn open_secrets(settings: &mut Value) {
    let Some(object) = settings.as_object_mut() else {
        return;
    };
    for name in SECRET_SETTING_KEYS {
        if object.get(*name).is_none_or(Value::is_null) {
            continue;
        }
        let encoded = object.get(*name).cloned();
        let plaintext = encoded
            .as_ref()
            .and_then(|value| secrets::open_value(name, value));
        match plaintext {
            Some(plaintext) => {
                object.insert((*name).to_owned(), Value::String(plaintext));
            }
            None => {
                object.insert((*name).to_owned(), Value::Null);
            }
        }
    }
}

fn normalize_settings(settings: &mut Value) {
    let timeout = update_inactivity_timeout_minutes(settings);
    let (requests_per_minute, requests_per_day) = virustotal_rate_limits(settings);
    let Some(object) = settings.as_object_mut() else {
        return;
    };
    let exclusions = normalize_exclusion_patterns(object.get("exclusion_patterns"));
    object.insert("exclusion_patterns".to_owned(), exclusions);
    object.insert(
        UPDATE_INACTIVITY_TIMEOUT_KEY.to_owned(),
        Value::from(timeout),
    );
    object.insert(
        VIRUSTOTAL_REQUESTS_PER_MINUTE_KEY.to_owned(),
        Value::from(requests_per_minute),
    );
    object.insert(
        VIRUSTOTAL_REQUESTS_PER_DAY_KEY.to_owned(),
        Value::from(requests_per_day),
    );
}

fn write_unlocked(paths: &Paths, settings: &Value) -> AppResult<()> {
    // Secrets must never reach the settings file unsealed. Cloning keeps the
    // in-memory settings readable for the caller that is about to return them.
    let mut sealed = settings.clone();
    // Refuse to write a credential we cannot seal. Nulling it instead would
    // make the save look successful while the secret was quietly discarded,
    // and the caller would report "stored" for something that never was.
    secrets::seal_settings(&mut sealed, SECRET_SETTING_KEYS).map_err(|error| {
        format!("cannot store this credential securely on this system: {error}")
    })?;
    let bytes = serde_json::to_vec_pretty(&sealed)
        .map_err(|error| format!("failed to encode settings: {error}"))?;
    atomic_write(&paths.config_dir.join(SETTINGS_FILE), &bytes, 0o600)
}

fn with_settings_lock<T>(paths: &Paths, operation: impl FnOnce() -> AppResult<T>) -> AppResult<T> {
    fs::create_dir_all(&paths.config_dir)
        .map_err(|error| format!("failed to create {}: {error}", paths.config_dir.display()))?;
    let lock_path = paths.config_dir.join(SETTINGS_LOCK_FILE);
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW)
        .open(&lock_path)
        .map_err(|error| format!("failed to open settings lock: {error}"))?;
    file.set_permissions(fs::Permissions::from_mode(0o600))
        .map_err(|error| format!("failed to restrict settings lock: {error}"))?;
    file.lock_exclusive()
        .map_err(|error| format!("failed to lock settings: {error}"))?;
    let result = operation();
    let unlock_result =
        fs2::FileExt::unlock(&file).map_err(|error| format!("failed to unlock settings: {error}"));
    match (result, unlock_result) {
        (Ok(value), Ok(())) => Ok(value),
        (Err(error), _) => Err(error),
        (_, Err(error)) => Err(error),
    }
}

fn backup_corrupted_file(path: &Path) -> AppResult<()> {
    let backup = Path::new(&format!("{}.corrupted", path.display())).to_path_buf();
    if backup.exists() {
        return Ok(());
    }
    fs::rename(path, &backup).map_err(|error| {
        format!(
            "failed to preserve corrupt settings {} as {}: {error}",
            path.display(),
            backup.display()
        )
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::common::{Context, Paths};
    use std::{fs, sync::Arc, thread};
    use tempfile::TempDir;

    fn paths(temp: &TempDir) -> Paths {
        Paths {
            home: temp.path().join("home"),
            config_dir: temp.path().join("config/linux-defender"),
            data_dir: temp.path().join("data/linux-defender"),
        }
    }

    #[test]
    fn settings_symlink_is_not_followed() {
        use std::os::unix::fs::symlink;

        let temp = TempDir::new().expect("temporary directory");
        let paths = paths(&temp);
        fs::create_dir_all(&paths.config_dir).expect("config directory");
        let target = temp.path().join("outside.json");
        fs::write(&target, br#"{"outside":true}"#).expect("target settings");
        symlink(&target, paths.config_dir.join(SETTINGS_FILE)).expect("symlink");

        let error = read(&paths).expect_err("symlinked settings must be rejected");
        assert!(error.contains("failed to read"), "{error}");
    }

    #[test]
    fn non_boolean_fallback_disable_still_purges_plaintext_secrets() {
        let temp = TempDir::new().expect("temporary directory");
        let context = Context::with_paths(paths(&temp)).expect("context");
        let fallback = crate::credentials::PLAINTEXT_FALLBACK_SETTING;
        let mut seeded = serde_json::Map::new();
        seeded.insert(fallback.to_owned(), Value::Bool(true));
        for key in SECRET_SETTING_KEYS {
            seeded.insert((*key).to_owned(), Value::String("plaintext-secret".into()));
        }
        context
            .update_settings(Value::Object(seeded))
            .expect("seed settings");
        let _ = dispatch(&context, "update", json!({ fallback: Value::Null })).expect("dispatch");
        let stored = context.settings().expect("read settings");
        for key in SECRET_SETTING_KEYS {
            assert!(
                stored.get(*key).is_none_or(Value::is_null),
                "secret {key} was not purged"
            );
        }
    }

    #[test]
    fn fallback_secrets_are_sealed_on_disk_and_open_transparently() {
        let temp = TempDir::new().expect("temporary directory");
        let paths = paths(&temp);
        let context = Context::with_paths(paths.clone()).expect("context");
        let fallback = crate::credentials::PLAINTEXT_FALLBACK_SETTING;
        let mut seeded = serde_json::Map::new();
        seeded.insert(fallback.to_owned(), Value::Bool(true));
        context
            .update_settings(Value::Object(seeded))
            .expect("seed settings");
        let accounts = [
            crate::credentials::Account::VirusTotalApiKey,
            crate::credentials::Account::UrlscanApiKey,
            crate::credentials::Account::UrlhausAuthKey,
            crate::credentials::Account::PortmasterApiToken,
        ];
        for account in accounts {
            context
                .update_settings(json!({account.fallback_setting(): "plaintext-secret"}))
                .expect("seed secret");
        }
        // On disk every value must be sealed, never the plaintext.
        let raw = fs::read_to_string(paths.config_dir.join(SETTINGS_FILE)).expect("read settings");
        assert!(
            !raw.contains("plaintext-secret"),
            "a secret reached disk in the clear: {raw}"
        );
        for account in accounts {
            let stored: Value = serde_json::from_str(&raw).expect("parse settings");
            let value = stored
                .get(account.fallback_setting())
                .and_then(Value::as_str)
                .expect("sealed value");
            // The message deliberately names no account and no value: a failed
            // assertion must not be the thing that puts a secret in a log.
            assert!(
                secrets::is_sealed(value),
                "a stored credential was not sealed"
            );
        }
        // The core still sees plaintext, so authentication keeps working.
        let stored = context.settings().expect("read settings");
        for account in accounts {
            assert_eq!(
                stored
                    .get(account.fallback_setting())
                    .and_then(Value::as_str),
                Some("plaintext-secret"),
                "a sealed credential did not open"
            );
        }
    }

    #[test]
    fn generic_settings_update_cannot_redirect_config_paths() {
        let temp = TempDir::new().expect("temporary directory");
        let context = Context::with_paths(paths(&temp)).expect("context");
        for key in [
            "clamd_conf_path",
            "freshclam_conf_path",
            "clamd_conf_target",
            "freshclam_conf_target",
        ] {
            let error = dispatch(&context, "update", json!({key: "/etc/passwd"})).unwrap_err();
            assert!(error.contains("configuration page"), "{error}");
        }
        let settings = context.settings().expect("settings read");
        assert_eq!(settings["clamd_conf_path"], "");
        assert_eq!(settings["freshclam_conf_path"], "");
        assert!(settings.get("clamd_conf_target").is_none());
        assert!(settings.get("freshclam_conf_target").is_none());
    }

    #[test]
    fn update_inactivity_timeout_round_trips_and_preserves_unknown_settings() {
        let temp = TempDir::new().expect("temporary directory");
        let context = Context::with_paths(paths(&temp)).expect("context");
        for minutes in [1, 10, 1440] {
            context
                .update_settings(json!({
                    "update_inactivity_timeout_minutes": minutes,
                    "future_setting": {"retained": true}
                }))
                .expect("settings saved");
            let settings = context.settings().expect("settings read");
            assert_eq!(settings["update_inactivity_timeout_minutes"], minutes);
            assert_eq!(settings["future_setting"], json!({"retained": true}));
        }
    }

    #[test]
    fn urlscan_missing_key_action_defaults_and_round_trips() {
        let temp = TempDir::new().expect("temporary directory");
        let context = Context::with_paths(paths(&temp)).expect("context");
        assert_eq!(
            context.settings().expect("settings read")["urlscan_remember_no_key_action"],
            "none"
        );
        context
            .update_settings(json!({"urlscan_remember_no_key_action": "open_website"}))
            .expect("settings saved");
        let settings = context.settings().expect("settings read");
        assert_eq!(settings["urlscan_remember_no_key_action"], "open_website");
        assert_eq!(settings["virustotal_remember_no_key_action"], "none");
    }

    #[test]
    fn virustotal_rate_limits_default_to_the_free_tier_and_reject_invalid_values() {
        let temp = TempDir::new().expect("temporary directory");
        let paths = paths(&temp);
        let settings = read(&paths).expect("read defaults");
        assert_eq!(settings["virustotal_requests_per_minute"], 4);
        assert_eq!(settings["virustotal_requests_per_day"], 500);
        assert_eq!(virustotal_rate_limits(&settings), (4, 500));

        let premium = update(
            &paths,
            json!({"virustotal_requests_per_minute": 0, "virustotal_requests_per_day": 30000}),
        )
        .expect("save limits");
        assert_eq!(virustotal_rate_limits(&premium), (0, 30000));

        for invalid in [
            json!(-1),
            json!(1.5),
            json!("10"),
            json!(null),
            json!(20_000_000),
        ] {
            let settings = update(
                &paths,
                json!({
                    "virustotal_requests_per_minute": invalid.clone(),
                    "virustotal_requests_per_day": invalid,
                }),
            )
            .expect("save invalid limits");
            assert_eq!(virustotal_rate_limits(&settings), (4, 500));
            assert_eq!(settings["virustotal_requests_per_minute"], 4);
            assert_eq!(settings["virustotal_requests_per_day"], 500);
        }
    }

    #[test]
    fn legacy_settings_without_update_inactivity_timeout_use_default() {
        let temp = TempDir::new().expect("temporary directory");
        let paths = paths(&temp);
        fs::create_dir_all(&paths.config_dir).expect("config directory");
        fs::write(
            paths.config_dir.join(SETTINGS_FILE),
            br#"{"future_setting":{"retained":true}}"#,
        )
        .expect("write legacy settings");
        let settings = read(&paths).expect("read settings");
        assert_eq!(settings["update_inactivity_timeout_minutes"], 10);
        assert_eq!(settings["future_setting"], json!({"retained": true}));
    }

    #[test]
    fn invalid_update_inactivity_timeout_is_normalized_and_persisted() {
        let temp = TempDir::new().expect("temporary directory");
        let paths = paths(&temp);
        fs::create_dir_all(&paths.config_dir).expect("config directory");
        let settings_path = paths.config_dir.join(SETTINGS_FILE);
        for invalid in [
            json!(null),
            json!(0),
            json!(-1),
            json!(1.5),
            json!(1441),
            json!("10"),
            json!([]),
        ] {
            fs::write(
                &settings_path,
                serde_json::to_vec(&json!({
                    "update_inactivity_timeout_minutes": invalid,
                    "future_setting": {"retained": true}
                }))
                .expect("encode settings"),
            )
            .expect("write settings");
            let settings = read(&paths).expect("read settings");
            let persisted: Value =
                serde_json::from_slice(&fs::read(&settings_path).expect("read file"))
                    .expect("decode settings");
            assert_eq!(settings["update_inactivity_timeout_minutes"], 10);
            assert_eq!(persisted["update_inactivity_timeout_minutes"], 10);
            assert_eq!(persisted["future_setting"], json!({"retained": true}));
        }
        let updated = update(&paths, json!({"update_inactivity_timeout_minutes": 0}))
            .expect("update settings");
        assert_eq!(updated["update_inactivity_timeout_minutes"], 10);
        assert_eq!(updated["future_setting"], json!({"retained": true}));
    }

    #[test]
    fn normalizes_legacy_exclusions_without_losing_unknown_settings() {
        let temp = TempDir::new().expect("temporary directory");
        let context = Context::with_paths(paths(&temp)).expect("context");
        context.update_settings(json!({
            "exclusion_patterns": ["/tmp/cache", {"pattern":"node_modules", "enabled":false}, {"pattern":"node_modules"}, {"pattern":"ignored", "type":"invalid"}],
            "future_setting": {"retained": true}
        })).expect("settings saved");
        let settings = context.settings().expect("settings read");
        assert_eq!(settings["future_setting"]["retained"], true);
        assert_eq!(
            settings["exclusion_patterns"][0],
            json!({"pattern":"/tmp/cache", "type":"file", "enabled":true})
        );
        assert_eq!(
            settings["exclusion_patterns"][1],
            json!({"pattern":"node_modules", "type":"directory", "enabled":false})
        );
        assert_eq!(
            settings["exclusion_patterns"][2],
            json!({"pattern":"ignored", "type":"pattern", "enabled":true})
        );
    }

    #[test]
    fn defaults_to_the_brand_accent() {
        assert_eq!(default_settings()["appearance_system_accent"], false);
    }

    #[test]
    fn preserves_a_single_corrupt_backup_and_recovers_defaults() {
        let temp = TempDir::new().expect("temporary directory");
        let paths = paths(&temp);
        fs::create_dir_all(&paths.config_dir).expect("config directory");
        fs::write(paths.config_dir.join(SETTINGS_FILE), b"not json").expect("corrupt settings");
        let context = Context::with_paths(paths.clone()).expect("context");
        assert_eq!(context.settings().expect("recovered")["language"], "auto");
        assert_eq!(
            fs::read(paths.config_dir.join("settings.json.corrupted")).expect("backup"),
            b"not json"
        );
    }

    #[test]
    fn concurrent_context_updates_preserve_each_patch() {
        let temp = TempDir::new().expect("temporary directory");
        let paths = Arc::new(paths(&temp));
        let mut threads = Vec::new();
        for index in 0..12 {
            let paths = Arc::clone(&paths);
            let mut patch = serde_json::Map::new();
            patch.insert(format!("writer_{index}"), Value::from(index));
            threads.push(thread::spawn(move || {
                Context::with_paths((*paths).clone())
                    .expect("context")
                    .update_settings(Value::Object(patch))
                    .expect("update");
            }));
        }
        for thread in threads {
            thread.join().expect("writer completed");
        }
        let settings = Context::with_paths((*paths).clone())
            .expect("context")
            .settings()
            .expect("read");
        for index in 0..12 {
            assert_eq!(settings[format!("writer_{index}")], index);
        }
    }
}
