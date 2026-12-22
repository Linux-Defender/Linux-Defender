use linux_defender_core::common::{Context, Paths};
use linux_defender_core::quarantine::dispatch;
use rusqlite::{params, Connection};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::fs;
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::os::unix::fs::{symlink, PermissionsExt};
use std::path::{Path, PathBuf};
use tempfile::TempDir;

struct TestContext {
    root: TempDir,
    context: Context,
}

impl TestContext {
    fn new() -> Self {
        let root = tempfile::tempdir().unwrap();
        let home = root.path().join("home");
        let config_dir = root.path().join("config/linux-defender");
        let data_dir = root.path().join("data/linux-defender");
        fs::create_dir_all(&home).unwrap();
        Self {
            context: Context::with_paths(Paths {
                home,
                config_dir,
                data_dir,
            })
            .unwrap(),
            root,
        }
    }

    fn data_dir(&self) -> PathBuf {
        self.root.path().join("data/linux-defender")
    }

    fn quarantine_dir(&self) -> PathBuf {
        self.data_dir().join("quarantine")
    }
}

fn quarantine(context: &Context, path: &Path) -> Value {
    dispatch(
        context,
        "quarantine",
        json!({"path": path.to_string_lossy(), "threat_name": "Test.Signature"}),
    )
    .unwrap()
}

fn seed_entry(
    test: &TestContext,
    detection_date: &str,
    original_path: &[u8],
    threat_name: &str,
    file_size: i64,
) -> i64 {
    dispatch(&test.context, "list", json!({})).unwrap();
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    let sequence = connection
        .query_row("SELECT COUNT(*) FROM quarantine", [], |row| {
            row.get::<_, i64>(0)
        })
        .unwrap();
    connection
        .execute(
            "INSERT INTO quarantine (original_path, quarantine_path, threat_name, detection_date, file_size, file_hash, original_permissions)
             VALUES (?1, ?2, ?3, ?4, ?5, ?6, 420)",
            params![
                original_path,
                format!("/fixture-payload-{sequence}"),
                threat_name,
                detection_date,
                file_size,
                format!("fixture-hash-{sequence}"),
            ],
        )
        .unwrap();
    connection.last_insert_rowid()
}

fn ui_list(context: &Context, arguments: Value) -> Value {
    dispatch(context, "list", arguments).unwrap()
}

fn listed_ids(response: &Value) -> Vec<i64> {
    response["entries"]
        .as_array()
        .unwrap()
        .iter()
        .map(|entry| entry["id"].as_i64().unwrap())
        .collect()
}

fn sha256(bytes: &[u8]) -> String {
    hex::encode(Sha256::digest(bytes))
}

#[test]
fn a_delete_never_drops_an_entry_while_the_quarantine_folder_is_missing() {
    // A missing folder may be an unmounted volume that still holds the file.
    // Dropping the entry then would lose the only record of a quarantined
    // threat, so the entry must survive until the folder is back.
    let test = TestContext::new();
    let source = test.root.path().join("unsafe.bin");
    fs::write(&source, b"malicious bytes").unwrap();
    let quarantined = quarantine(&test.context, &source);
    assert_eq!(quarantined["status"], "success", "{quarantined}");
    let id = quarantined["entry"]["id"].as_i64().unwrap();

    // Take the folder away without deleting anything the database knows about.
    let moved = test.root.path().join("quarantine-unmounted");
    fs::rename(test.quarantine_dir(), &moved).unwrap();
    let deleted = dispatch(&test.context, "delete", json!({"id": id})).unwrap();
    assert_ne!(
        deleted["status"], "success",
        "a delete must not succeed while the folder is missing: {deleted}"
    );
    fs::rename(&moved, test.quarantine_dir()).unwrap();
    let listed = dispatch(&test.context, "list", json!({})).unwrap();
    let ids: Vec<i64> = listed["entries"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(|entry| entry["id"].as_i64())
        .collect();
    assert!(
        ids.contains(&id),
        "the entry was lost while the folder was away"
    );

    // With the folder back but the payload genuinely gone, the delete works so
    // a stale entry can still be cleared.
    let payload = PathBuf::from(quarantined["entry"]["quarantine_path"].as_str().unwrap());
    fs::remove_file(&payload).unwrap();
    let deleted = dispatch(&test.context, "delete", json!({"id": id})).unwrap();
    assert_eq!(deleted["status"], "success", "{deleted}");
}

#[test]
fn a_delete_keeps_the_entry_when_an_unmounted_root_leaves_an_empty_directory() {
    let test = TestContext::new();
    let source = test.root.path().join("still-on-volume.bin");
    fs::write(&source, b"payload").unwrap();
    let quarantined = quarantine(&test.context, &source);
    assert_eq!(quarantined["status"], "success", "{quarantined}");
    let id = quarantined["entry"]["id"].as_i64().unwrap();
    let payload = PathBuf::from(quarantined["entry"]["quarantine_path"].as_str().unwrap());

    // An unmounted volume leaves a plain directory at the mount point. It is
    // empty, so the payload looks gone while the file is still on the volume.
    let detached = test.root.path().join("detached-volume");
    fs::rename(test.quarantine_dir(), &detached).unwrap();
    fs::create_dir(test.quarantine_dir()).unwrap();

    let deleted = dispatch(&test.context, "delete", json!({"id": id})).unwrap();
    assert_ne!(deleted["status"], "success", "{deleted}");
    assert_eq!(
        dispatch(&test.context, "statistics", json!({})).unwrap()["entry_count"],
        1
    );
    assert_eq!(
        fs::read(detached.join(payload.file_name().unwrap())).unwrap(),
        b"payload"
    );
}

#[test]
fn a_delete_keeps_the_entry_when_a_copied_marker_is_in_a_second_directory() {
    let test = TestContext::new();
    let source = test.root.path().join("still-on-original-volume.bin");
    fs::write(&source, b"payload").unwrap();
    let quarantined = quarantine(&test.context, &source);
    assert_eq!(quarantined["status"], "success", "{quarantined}");
    let id = quarantined["entry"]["id"].as_i64().unwrap();
    let payload = PathBuf::from(quarantined["entry"]["quarantine_path"].as_str().unwrap());

    // Simulate the original quarantine volume being unmounted with the payload
    // still on it, while its marker was copied into a replacement root.
    let detached = test.root.path().join("detached-original-volume");
    fs::rename(test.quarantine_dir(), &detached).unwrap();
    fs::create_dir(test.quarantine_dir()).unwrap();
    fs::copy(
        detached.join(".linux-defender-directory-id"),
        test.quarantine_dir().join(".linux-defender-directory-id"),
    )
    .unwrap();

    let deleted = dispatch(&test.context, "delete", json!({"id": id})).unwrap();
    assert_ne!(
        deleted["status"], "success",
        "a copied marker must not prove the original payload is gone: {deleted}"
    );
    assert_eq!(
        dispatch(&test.context, "statistics", json!({})).unwrap()["entry_count"],
        1
    );
    assert_eq!(
        fs::read(detached.join(payload.file_name().unwrap())).unwrap(),
        b"payload"
    );
}

#[test]
fn a_delete_keeps_the_entry_when_the_marker_is_a_plain_legacy_uuid() {
    let test = TestContext::new();
    let source = test.root.path().join("downgraded-marker.bin");
    fs::write(&source, b"payload").unwrap();
    let quarantined = quarantine(&test.context, &source);
    let id = quarantined["entry"]["id"].as_i64().unwrap();
    let payload = PathBuf::from(quarantined["entry"]["quarantine_path"].as_str().unwrap());
    let marker = test.quarantine_dir().join(".linux-defender-directory-id");
    let current = fs::read_to_string(&marker).unwrap();
    let uuid = current.split_whitespace().nth(1).unwrap().to_owned();
    assert!(uuid::Uuid::try_parse(&uuid).is_ok());
    fs::remove_file(payload).unwrap();
    // A pre-v2 marker has no directory identity, so it cannot prove the
    // missing payload is gone either.
    fs::write(&marker, uuid).unwrap();

    let deleted = dispatch(&test.context, "delete", json!({"id": id})).unwrap();
    assert_ne!(deleted["status"], "success", "{deleted}");
    assert_eq!(
        dispatch(&test.context, "statistics", json!({})).unwrap()["entry_count"],
        1
    );
}

#[test]
fn a_delete_keeps_a_legacy_entry_without_a_directory_identity() {
    let test = TestContext::new();
    let source = test.root.path().join("legacy-missing.bin");
    fs::write(&source, b"payload").unwrap();
    let quarantined = quarantine(&test.context, &source);
    let id = quarantined["entry"]["id"].as_i64().unwrap();
    let payload = PathBuf::from(quarantined["entry"]["quarantine_path"].as_str().unwrap());
    fs::remove_file(payload).unwrap();
    // Rows written before the marker existed have no identity to verify, so a
    // missing payload is not proof that the payload is gone for good.
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    connection
        .execute(
            "UPDATE quarantine SET directory_id = NULL WHERE id = ?1",
            [id],
        )
        .unwrap();
    drop(connection);

    let deleted = dispatch(&test.context, "delete", json!({"id": id})).unwrap();
    assert_ne!(deleted["status"], "success", "{deleted}");
    assert_eq!(
        dispatch(&test.context, "statistics", json!({})).unwrap()["entry_count"],
        1
    );
}

#[test]
fn changing_quarantine_directory_keeps_previous_entries_manageable() {
    let test = TestContext::new();
    let first = test.root.path().join("first.bin");
    let second = test.root.path().join("second.bin");
    let third = test.root.path().join("third.bin");
    fs::write(&first, b"first payload").unwrap();
    fs::write(&second, b"second payload").unwrap();
    fs::write(&third, b"third payload").unwrap();
    let first_entry = quarantine(&test.context, &first);
    let second_entry = quarantine(&test.context, &second);
    assert_eq!(first_entry["status"], "success");
    assert_eq!(second_entry["status"], "success");
    let first_id = first_entry["entry"]["id"].as_i64().unwrap();
    let second_id = second_entry["entry"]["id"].as_i64().unwrap();
    let old_payload = PathBuf::from(second_entry["entry"]["quarantine_path"].as_str().unwrap());
    assert_eq!(old_payload.parent().unwrap(), test.quarantine_dir());

    let moved_root = test.data_dir().join("quarantine-moved");
    test.context
        .update_settings(json!({"quarantine_directory": moved_root.to_string_lossy()}))
        .unwrap();

    let restored = dispatch(&test.context, "restore", json!({"id": first_id})).unwrap();
    assert_eq!(restored["status"], "success", "{restored}");
    assert_eq!(fs::read(&first).unwrap(), b"first payload");

    let deleted = dispatch(&test.context, "delete", json!({"id": second_id})).unwrap();
    assert_eq!(deleted["status"], "success", "{deleted}");
    assert!(!old_payload.exists());

    // New payloads go to the new root while the old directory remains accepted.
    let third_entry = quarantine(&test.context, &third);
    assert_eq!(third_entry["status"], "success", "{third_entry}");
    let new_payload = PathBuf::from(third_entry["entry"]["quarantine_path"].as_str().unwrap());
    assert!(new_payload.starts_with(&moved_root));
    assert_eq!(
        dispatch(&test.context, "statistics", json!({})).unwrap()["entry_count"],
        1
    );
}

#[test]
fn cleanup_preview_reports_count_size_and_cutoff_before_deleting() {
    let test = TestContext::new();
    let old = test.root.path().join("old.bin");
    let recent = test.root.path().join("recent.bin");
    fs::write(&old, b"old payload").unwrap();
    fs::write(&recent, b"recent payload").unwrap();
    let old_entry = quarantine(&test.context, &old);
    let recent_entry = quarantine(&test.context, &recent);
    assert_eq!(old_entry["status"], "success");
    assert_eq!(recent_entry["status"], "success");
    let old_id = old_entry["entry"]["id"].as_i64().unwrap();
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    connection
        .execute(
            "UPDATE quarantine SET detection_date = ?1 WHERE id = ?2",
            params!["2020-01-01T00:00:00Z", old_id],
        )
        .unwrap();
    drop(connection);

    let preview = dispatch(&test.context, "cleanup_preview", json!({"days": 30})).unwrap();
    assert_eq!(preview["days"], 30);
    assert_eq!(preview["count"], 1);
    assert_eq!(preview["total_size"], "old payload".len() as u64);
    assert!(preview["cutoff"]
        .as_str()
        .is_some_and(|value| !value.is_empty()));

    let cleaned = dispatch(&test.context, "cleanup", json!({"days": 30})).unwrap();
    assert_eq!(cleaned["removed"], 1);
    let after = dispatch(&test.context, "cleanup_preview", json!({"days": 30})).unwrap();
    assert_eq!(after["count"], 0);
    assert_eq!(
        dispatch(&test.context, "statistics", json!({})).unwrap()["entry_count"],
        1
    );
}

#[test]
fn quarantines_and_restores_with_hash_permissions_and_secure_payload_modes() {
    let test = TestContext::new();
    let source = test.root.path().join("infected.bin");
    fs::write(&source, b"malicious bytes").unwrap();
    fs::set_permissions(&source, fs::Permissions::from_mode(0o755)).unwrap();

    let quarantined = quarantine(&test.context, &source);
    assert_eq!(quarantined["status"], "success");
    assert!(!source.exists());
    let entry = quarantined["entry"].clone();
    let payload = PathBuf::from(entry["quarantine_path"].as_str().unwrap());
    assert_eq!(fs::read(&payload).unwrap(), b"malicious bytes");
    assert_eq!(
        fs::metadata(&payload).unwrap().permissions().mode() & 0o777,
        0o400
    );
    assert_eq!(
        fs::metadata(test.quarantine_dir())
            .unwrap()
            .permissions()
            .mode()
            & 0o777,
        0o700
    );

    let restored = dispatch(&test.context, "restore", json!({"id": entry["id"]})).unwrap();
    assert_eq!(restored["status"], "success");
    assert_eq!(fs::read(&source).unwrap(), b"malicious bytes");
    assert_eq!(
        fs::metadata(&source).unwrap().permissions().mode() & 0o777,
        0o755
    );
    assert!(!payload.exists());
    assert_eq!(
        dispatch(&test.context, "list", json!({})).unwrap()["entry_count"],
        0
    );
}

#[test]
fn restores_legacy_blob_paths_and_in_place_schema_without_path_conversion() {
    let test = TestContext::new();
    let quarantine_dir = test.quarantine_dir();
    fs::create_dir_all(&quarantine_dir).unwrap();
    let original = test
        .root
        .path()
        .join(std::ffi::OsString::from_vec(b"restored-\xff.bin".to_vec()));
    let payload = quarantine_dir.join("legacy-payload.bin");
    let bytes = b"legacy bytes";
    fs::write(&payload, bytes).unwrap();
    fs::set_permissions(&payload, fs::Permissions::from_mode(0o400)).unwrap();

    let database = test.data_dir().join("quarantine.db");
    fs::create_dir_all(database.parent().unwrap()).unwrap();
    let connection = Connection::open(&database).unwrap();
    connection
        .execute_batch(
            "CREATE TABLE quarantine (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            original_path TEXT NOT NULL,
            quarantine_path TEXT NOT NULL UNIQUE,
            threat_name TEXT NOT NULL,
            detection_date TEXT NOT NULL,
            file_size INTEGER NOT NULL,
            file_hash TEXT NOT NULL
        );",
        )
        .unwrap();
    connection.execute(
        "INSERT INTO quarantine (original_path, quarantine_path, threat_name, detection_date, file_size, file_hash) VALUES (?1, ?2, ?3, ?4, ?5, ?6)",
        params![
            original.as_os_str().as_bytes(),
            payload.to_string_lossy().to_string(),
            "Legacy.Signature",
            "2000-01-01T00:00:00",
            bytes.len() as i64,
            sha256(bytes),
        ],
    ).unwrap();
    drop(connection);

    let restored = dispatch(&test.context, "restore", json!({"id": 1})).unwrap();
    assert_eq!(restored["status"], "success");
    assert_eq!(fs::read(&original).unwrap(), bytes);
    assert_eq!(
        original.file_name().unwrap().as_bytes(),
        b"restored-\xff.bin"
    );
    assert!(!payload.exists());

    let connection = Connection::open(database).unwrap();
    let columns = connection
        .prepare("PRAGMA table_info(quarantine)")
        .unwrap()
        .query_map([], |row| row.get::<_, String>(1))
        .unwrap()
        .collect::<Result<Vec<_>, _>>()
        .unwrap();
    assert!(columns
        .iter()
        .any(|column| column == "original_permissions"));
    assert!(columns.iter().any(|column| column == "state"));
}

#[test]
fn hash_tampering_blocks_restore_and_preserves_the_payload() {
    let test = TestContext::new();
    let source = test.root.path().join("infected.bin");
    fs::write(&source, b"original payload").unwrap();
    let quarantined = quarantine(&test.context, &source);
    let entry = &quarantined["entry"];
    let payload = PathBuf::from(entry["quarantine_path"].as_str().unwrap());
    fs::set_permissions(&payload, fs::Permissions::from_mode(0o600)).unwrap();
    fs::write(&payload, b"tampered payload").unwrap();

    let restored = dispatch(&test.context, "restore", json!({"id": entry["id"]})).unwrap();
    assert_eq!(restored["status"], "error");
    assert!(!source.exists());
    assert_eq!(fs::read(&payload).unwrap(), b"tampered payload");
    let listed = dispatch(&test.context, "list", json!({})).unwrap();
    assert_eq!(listed["entry_count"], 1);
    assert_eq!(listed["entries"][0]["id"], entry["id"]);
}

#[test]
fn restore_never_overwrites_an_existing_file_or_destination_symlink() {
    let test = TestContext::new();
    let source = test.root.path().join("infected.bin");
    let victim = test.root.path().join("victim.txt");
    fs::write(&source, b"quarantined payload").unwrap();
    fs::write(&victim, b"do not touch").unwrap();
    let quarantined = quarantine(&test.context, &source);
    let entry = &quarantined["entry"];
    let payload = PathBuf::from(entry["quarantine_path"].as_str().unwrap());

    symlink(&victim, &source).unwrap();
    let restored = dispatch(&test.context, "restore", json!({"id": entry["id"]})).unwrap();
    assert_eq!(restored["status"], "restore_destination_exists");
    assert_eq!(fs::read(&victim).unwrap(), b"do not touch");
    assert!(payload.exists());
}

#[test]
fn rejects_source_symlinks_without_touching_their_targets() {
    let test = TestContext::new();
    let target = test.root.path().join("target.bin");
    let link = test.root.path().join("infected-link.bin");
    fs::write(&target, b"target bytes").unwrap();
    symlink(&target, &link).unwrap();

    let result = quarantine(&test.context, &link);
    assert_eq!(result["status"], "error");
    assert_eq!(fs::read(&target).unwrap(), b"target bytes");
    assert!(link.symlink_metadata().unwrap().file_type().is_symlink());
}

#[test]
fn cleanup_removes_only_old_payloads_that_are_really_gone() {
    let test = TestContext::new();
    let source = test.root.path().join("old.bin");
    fs::write(&source, b"old payload").unwrap();
    let result = quarantine(&test.context, &source);
    let id = result["entry"]["id"].as_i64().unwrap();
    let payload = PathBuf::from(result["entry"]["quarantine_path"].as_str().unwrap());
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    connection
        .execute(
            "UPDATE quarantine SET detection_date = '2000-01-01T00:00:00' WHERE id = ?1",
            [id],
        )
        .unwrap();
    drop(connection);

    assert_eq!(
        dispatch(&test.context, "cleanup", json!({"days": 30})).unwrap()["removed"],
        1
    );
    assert!(!payload.exists());
    assert_eq!(
        dispatch(&test.context, "statistics", json!({})).unwrap()["entry_count"],
        0
    );
}

#[test]
fn restore_masks_tampered_permission_bits_before_creating_the_destination() {
    let test = TestContext::new();
    let source = test.root.path().join("permission-mask.bin");
    fs::write(&source, b"payload").unwrap();
    let quarantined = quarantine(&test.context, &source);
    let id = quarantined["entry"]["id"].as_i64().unwrap();
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    connection
        .execute_batch("PRAGMA ignore_check_constraints=ON")
        .unwrap();
    connection
        .execute(
            "UPDATE quarantine SET original_permissions = 3565 WHERE id = ?1",
            [id],
        )
        .unwrap();
    drop(connection);

    let restored = dispatch(&test.context, "restore", json!({"id": id})).unwrap();
    assert_eq!(restored["status"], "success");
    assert_eq!(
        fs::metadata(source).unwrap().permissions().mode() & 0o7777,
        0o755
    );
}

#[test]
fn startup_reconciles_durable_pending_intent_only_when_original_is_confirmed_missing() {
    let test = TestContext::new();
    let original = test.root.path().join("lost-before-finalize.bin");
    let payload = test.quarantine_dir().join("pending-payload");
    fs::create_dir_all(test.quarantine_dir()).unwrap();
    let bytes = b"pending payload";
    fs::write(&payload, bytes).unwrap();
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    connection.execute_batch(
        "CREATE TABLE quarantine_pending (
             quarantine_path TEXT PRIMARY KEY, original_path TEXT NOT NULL, threat_name TEXT NOT NULL,
             file_size INTEGER NOT NULL, file_hash TEXT NOT NULL, original_permissions INTEGER NOT NULL
         )",
    ).unwrap();
    connection
        .execute(
            "INSERT INTO quarantine_pending VALUES (?1, ?2, 'Crash.Test', ?3, ?4, 420)",
            params![
                payload.as_os_str().as_bytes(),
                original.as_os_str().as_bytes(),
                bytes.len() as i64,
                sha256(bytes)
            ],
        )
        .unwrap();
    drop(connection);

    let listed = dispatch(&test.context, "list", json!({})).unwrap();
    let expected_payload = payload.to_string_lossy().into_owned();
    assert_eq!(listed["entry_count"], 1);
    assert_eq!(
        listed["entries"][0]["quarantine_path"].as_str(),
        Some(expected_payload.as_str())
    );
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    assert_eq!(
        connection
            .query_row("SELECT COUNT(*) FROM quarantine_pending", [], |row| row
                .get::<_, i64>(0))
            .unwrap(),
        0
    );
}

#[test]
fn startup_preserves_pending_payload_when_an_original_replacement_exists() {
    let test = TestContext::new();
    let original = test.root.path().join("replacement.bin");
    let payload = test.quarantine_dir().join("pending-replacement");
    fs::create_dir_all(test.quarantine_dir()).unwrap();
    fs::write(&original, b"replacement").unwrap();
    let bytes = b"pending payload";
    fs::write(&payload, bytes).unwrap();
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    connection.execute_batch(
        "CREATE TABLE quarantine_pending (
             quarantine_path TEXT PRIMARY KEY, original_path TEXT NOT NULL, threat_name TEXT NOT NULL,
             file_size INTEGER NOT NULL, file_hash TEXT NOT NULL, original_permissions INTEGER NOT NULL
         )",
    ).unwrap();
    connection
        .execute(
            "INSERT INTO quarantine_pending VALUES (?1, ?2, 'Crash.Test', ?3, ?4, 420)",
            params![
                payload.as_os_str().as_bytes(),
                original.as_os_str().as_bytes(),
                bytes.len() as i64,
                sha256(bytes)
            ],
        )
        .unwrap();
    drop(connection);

    assert_eq!(
        dispatch(&test.context, "list", json!({})).unwrap()["entry_count"],
        0
    );
    assert_eq!(fs::read(&original).unwrap(), b"replacement");
    assert_eq!(fs::read(&payload).unwrap(), bytes);
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    assert_eq!(
        connection
            .query_row("SELECT COUNT(*) FROM quarantine_pending", [], |row| row
                .get::<_, i64>(0))
            .unwrap(),
        1
    );
}

#[test]
fn cleanup_preserves_metadata_when_the_payload_root_is_unavailable() {
    let test = TestContext::new();
    let source = test.root.path().join("unavailable-root.bin");
    fs::write(&source, b"payload").unwrap();
    let quarantined = quarantine(&test.context, &source);
    let id = quarantined["entry"]["id"].as_i64().unwrap();
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    connection.execute(
        "UPDATE quarantine SET quarantine_path = ?1, detection_date = '2000-01-01T00:00:00' WHERE id = ?2",
        params![b"/proc/linux-defender-unavailable-payload".as_slice(), id],
    ).unwrap();
    drop(connection);

    assert_eq!(
        dispatch(&test.context, "cleanup", json!({"days": 30})).unwrap()["removed"],
        0
    );
    assert_eq!(
        dispatch(&test.context, "statistics", json!({})).unwrap()["entry_count"],
        1
    );
}

#[test]
fn passive_listing_preserves_an_entry_for_a_missing_historical_quarantine_root() {
    let test = TestContext::new();
    let source = test.root.path().join("historical-root.bin");
    fs::write(&source, b"payload").unwrap();
    let quarantined = quarantine(&test.context, &source);
    let id = quarantined["entry"]["id"].as_i64().unwrap();
    let unavailable_root = test.root.path().join("detached-volume/quarantine");
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    connection
        .execute(
            "UPDATE quarantine SET quarantine_path = ?1 WHERE id = ?2",
            params![
                unavailable_root
                    .join("historical-payload")
                    .as_os_str()
                    .as_bytes(),
                id
            ],
        )
        .unwrap();
    drop(connection);

    let listed = dispatch(&test.context, "list", json!({})).unwrap();
    assert_eq!(listed["entry_count"], 1);
    assert_eq!(listed["entries"][0]["id"], id);
}

#[test]
fn startup_preserves_an_unverified_pending_payload_for_manual_recovery() {
    let test = TestContext::new();
    let original = test.root.path().join("missing-original.bin");
    let payload = test.quarantine_dir().join("unverified-pending");
    fs::create_dir_all(test.quarantine_dir()).unwrap();
    fs::write(&payload, b"payload changed after crash").unwrap();
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    connection.execute_batch(
        "CREATE TABLE quarantine_pending (
             quarantine_path TEXT PRIMARY KEY, original_path TEXT NOT NULL, threat_name TEXT NOT NULL,
             file_size INTEGER NOT NULL, file_hash TEXT NOT NULL, original_permissions INTEGER NOT NULL
         )",
    ).unwrap();
    connection.execute(
        "INSERT INTO quarantine_pending VALUES (?1, ?2, 'Crash.Test', 1, 'not-a-valid-hash', 420)",
        params![payload.as_os_str().as_bytes(), original.as_os_str().as_bytes()],
    ).unwrap();
    drop(connection);

    assert_eq!(
        dispatch(&test.context, "list", json!({})).unwrap()["entry_count"],
        0
    );
    assert!(payload.exists());
    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    assert_eq!(
        connection
            .query_row("SELECT COUNT(*) FROM quarantine_pending", [], |row| row
                .get::<_, i64>(0))
            .unwrap(),
        1
    );
}

#[test]
fn ui_list_pages_tied_dates_preserves_anchor_and_seeks_past_deleted_cursor_rows() {
    let test = TestContext::new();
    let first_id = seed_entry(&test, "2024-01-01T00:00:00Z", b"/fixture/first", "First", 1);
    let second_id = seed_entry(
        &test,
        "2024-02-01T00:00:00Z",
        b"/fixture/second",
        "Second",
        2,
    );
    let third_id = seed_entry(&test, "2024-02-01T00:00:00Z", b"/fixture/third", "Third", 3);
    let fourth_id = seed_entry(
        &test,
        "2024-03-01T00:00:00Z",
        b"/fixture/fourth",
        "Fourth",
        4,
    );

    let first = ui_list(
        &test.context,
        json!({"schema": "ui", "limit": 2, "search": "", "search_locale": "und", "cursor": null}),
    );
    assert_eq!(listed_ids(&first), vec![fourth_id, third_id]);
    assert_eq!(first["matched_count"], 4);
    let second = ui_list(
        &test.context,
        json!({"schema": "ui", "limit": 2, "search": "", "search_locale": "und", "cursor": first["next_cursor"]}),
    );
    assert_eq!(listed_ids(&second), vec![second_id, first_id]);
    assert_eq!(second["next_cursor"], Value::Null);

    let canonical_first = ui_list(
        &test.context,
        json!({"schema": "ui", "limit": 2, "search": "", "search_locale": "und", "cursor": first["cursor"]}),
    );
    assert_eq!(listed_ids(&canonical_first), vec![fourth_id, third_id]);

    let newer_id = seed_entry(&test, "2025-01-01T00:00:00Z", b"/fixture/newer", "Newer", 5);
    seed_entry(
        &test,
        "2020-01-01T00:00:00Z",
        b"/fixture/backdated",
        "Backdated",
        6,
    );
    let anchored = ui_list(
        &test.context,
        json!({"schema": "ui", "limit": 2, "search": "", "search_locale": "und", "cursor": first["cursor"]}),
    );
    assert_eq!(listed_ids(&anchored), vec![fourth_id, third_id]);
    assert_eq!(anchored["entry_count"], 6);
    assert_eq!(anchored["matched_count"], 4);
    let refreshed = ui_list(
        &test.context,
        json!({"schema": "ui", "limit": 2, "search": "", "search_locale": "und", "cursor": null}),
    );
    assert_eq!(listed_ids(&refreshed), vec![newer_id, fourth_id]);

    let connection = Connection::open(test.data_dir().join("quarantine.db")).unwrap();
    connection
        .execute("DELETE FROM quarantine WHERE id = ?1", [third_id])
        .unwrap();
    drop(connection);
    let after_deleted_cursor = ui_list(
        &test.context,
        json!({"schema": "ui", "limit": 2, "search": "", "search_locale": "und", "cursor": first["next_cursor"]}),
    );
    assert_eq!(listed_ids(&after_deleted_cursor), vec![second_id, first_id]);
}

#[test]
fn ui_list_keeps_global_statistics_separate_from_anchored_search_matches() {
    let test = TestContext::new();
    seed_entry(&test, "2024-01-01T00:00:00Z", b"/fixture/alpha", "Alpha", 5);
    seed_entry(&test, "2024-02-01T00:00:00Z", b"/fixture/beta", "Beta", 7);
    seed_entry(
        &test,
        "2024-03-01T00:00:00Z",
        b"/fixture/delta",
        "Delta",
        11,
    );

    let filtered = ui_list(
        &test.context,
        json!({"schema": "ui", "limit": 20, "search": "ta", "search_locale": "und", "cursor": null}),
    );
    assert_eq!(filtered["entry_count"], 3);
    assert_eq!(filtered["total_size"], 23);
    assert_eq!(filtered["matched_count"], 2);
    assert_eq!(listed_ids(&filtered).len(), 2);

    let empty = ui_list(
        &test.context,
        json!({"schema": "ui", "limit": 20, "search": "no match", "search_locale": "und", "cursor": null}),
    );
    assert_eq!(empty["matched_count"], 0);
    assert_eq!(empty["entries"], json!([]));
    assert_ne!(empty["cursor"], Value::Null);
}

#[test]
fn ui_list_uses_bounded_defaults_and_rejects_invalid_request_arguments() {
    let test = TestContext::new();
    let empty = ui_list(&test.context, json!({"schema": "ui"}));
    assert_eq!(empty["entries"], json!([]));
    assert_eq!(empty["cursor"], Value::Null);

    seed_entry(&test, "2024-01-01T00:00:00Z", b"/fixture/entry", "Entry", 1);
    assert!(dispatch(&test.context, "list", json!({"schema": "ui", "limit": 0}),).is_err());
    assert!(dispatch(&test.context, "list", json!({"schema": "ui", "limit": 101}),).is_err());
    assert!(dispatch(
        &test.context,
        "list",
        json!({"schema": "ui", "limit": u64::MAX}),
    )
    .is_err());
    assert!(dispatch(
        &test.context,
        "list",
        json!({"schema": "ui", "cursor": "not-a-cursor"}),
    )
    .is_err());
    assert!(dispatch(&test.context, "list", json!({"schema": "ui", "cursor": []}),).is_err());
    assert!(dispatch(
        &test.context,
        "list",
        json!({"schema": "ui", "search_locale": "invalid-locale"}),
    )
    .is_err());
}

#[test]
fn ui_list_leaves_legacy_results_unbounded() {
    let test = TestContext::new();
    for index in 0..25 {
        seed_entry(
            &test,
            &format!("2024-01-{index:02}T00:00:00Z"),
            format!("/fixture/legacy-{index}").as_bytes(),
            "Legacy",
            1,
        );
    }

    let legacy = dispatch(&test.context, "list", json!({})).unwrap();
    assert_eq!(legacy["entries"].as_array().unwrap().len(), 25);
    assert!(legacy.get("matched_count").is_none());
    let bounded = ui_list(
        &test.context,
        json!({"schema": "ui", "search": "", "search_locale": "und", "cursor": null}),
    );
    assert_eq!(bounded["entries"].as_array().unwrap().len(), 20);
    assert_eq!(bounded["matched_count"], 25);
}

#[test]
fn ui_list_applies_locale_lowercasing_to_literals_and_lossy_paths_without_folding() {
    let test = TestContext::new();
    let threat_id = seed_entry(
        &test,
        "2024-01-01T00:00:00Z",
        b"/fixture/plain",
        "Istanbul",
        1,
    );
    let path_id = seed_entry(
        &test,
        "2024-02-01T00:00:00Z",
        b"/fixture/\xffIstanbul",
        "Unrelated",
        1,
    );
    let sharp_s_id = seed_entry(
        &test,
        "2024-03-01T00:00:00Z",
        b"/fixture/sharp-s",
        "Straße",
        1,
    );

    let turkish = ui_list(
        &test.context,
        json!({"schema": "ui", "limit": 20, "search": "\u{131}stanbul", "search_locale": "tr", "cursor": null}),
    );
    assert_eq!(turkish["matched_count"], 2);
    assert_eq!(listed_ids(&turkish), vec![path_id, threat_id]);

    let no_fold = ui_list(
        &test.context,
        json!({"schema": "ui", "limit": 20, "search": "STRASSE", "search_locale": "de", "cursor": null}),
    );
    assert_eq!(no_fold["matched_count"], 0);
    let sharp_s = ui_list(
        &test.context,
        json!({"schema": "ui", "limit": 20, "search": "straße", "search_locale": "de", "cursor": null}),
    );
    assert_eq!(listed_ids(&sharp_s), vec![sharp_s_id]);
}

#[test]
fn rescan_rejects_non_integer_ids() {
    let test = TestContext::new();
    let error = dispatch(&test.context, "rescan", json!({"ids": ["1"]})).unwrap_err();
    assert!(error.contains("quarantine.rescan ids must be integers"));

    let error = dispatch(&test.context, "rescan", json!({"ids": 1})).unwrap_err();
    assert!(error.contains("quarantine.rescan ids must be an array"));
}

#[test]
fn cleanup_rejects_overflowing_day_counts() {
    // A huge or maximum i64 must not wrap into a 1970 cutoff that deletes
    // every stored entry. The operation is allowed but removes nothing.
    for days in [i64::MAX, 144115188075876272] {
        let test = TestContext::new();
        let removed = dispatch(&test.context, "cleanup", json!({"days": days}))
            .expect("cleanup must not overflow")["removed"]
            .as_u64()
            .expect("removed count");
        assert_eq!(removed, 0);
    }
}
