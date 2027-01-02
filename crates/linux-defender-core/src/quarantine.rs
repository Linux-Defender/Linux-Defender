use crate::common::{expand_path, now_iso, path_from_wire, Context};
use crate::AppResult;
use base64::prelude::{Engine as _, BASE64_URL_SAFE_NO_PAD};
use icu_casemap::CaseMapper;
use icu_locale_core::Locale;
use rusqlite::types::ValueRef;
use rusqlite::{params, Connection, OpenFlags, Row, TransactionBehavior};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::ffi::{CStr, CString, OsStr, OsString};
use std::fs::{self, File, OpenOptions};
use std::io::{self, Read, Write};
use std::os::fd::{AsRawFd, FromRawFd};
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
use std::path::{Component, Path, PathBuf};
use std::sync::{
    atomic::{AtomicU64, Ordering},
    Mutex,
};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

const DB_MODE: u32 = 0o600;
const QUARANTINE_DIR_MODE: u32 = 0o700;
const DIRECTORY_ID_MARKER: &str = ".linux-defender-directory-id";
const DIRECTORY_MARKER_VERSION: &str = "v2";
const QUARANTINE_FILE_MODE: u32 = 0o400;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct DirectoryIdentity {
    device: u64,
    inode: u64,
}

fn parse_directory_marker(value: &str) -> Option<(String, DirectoryIdentity)> {
    let mut parts = value.split_whitespace();
    if parts.next()? != DIRECTORY_MARKER_VERSION {
        return None;
    }
    let id = parts.next()?;
    if uuid::Uuid::try_parse(id).is_err() {
        return None;
    }
    let device = parts.next()?.parse().ok()?;
    let inode = parts.next()?.parse().ok()?;
    if parts.next().is_some() {
        return None;
    }
    Some((id.to_owned(), DirectoryIdentity { device, inode }))
}
const BUFFER_SIZE: usize = 64 * 1024;
const SPACE_RESERVE: u64 = 10 * 1024 * 1024;
const CLEANUP_INTERVAL: Duration = Duration::from_secs(24 * 60 * 60);
const CLEANUP_CHECK_THROTTLE: Duration = Duration::from_secs(60);
static LAST_CLEANUP_CHECK: AtomicU64 = AtomicU64::new(0);

#[derive(Debug)]
struct HashMismatch;

impl std::fmt::Display for HashMismatch {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("file hash mismatch")
    }
}

impl std::error::Error for HashMismatch {}

#[derive(Clone, Debug)]
struct RawPath(Vec<u8>);

impl RawPath {
    fn from_path(path: &Path) -> Self {
        Self(path.as_os_str().as_bytes().to_vec())
    }

    fn as_path(&self) -> PathBuf {
        PathBuf::from(OsString::from_vec(self.0.clone()))
    }

    fn display(&self) -> String {
        String::from_utf8_lossy(&self.0).into_owned()
    }
}

#[derive(Clone, Debug)]
pub struct QuarantineEntry {
    pub id: i64,
    original_path: RawPath,
    quarantine_path: RawPath,
    pub threat_name: String,
    pub detection_date: String,
    pub file_size: u64,
    pub file_hash: String,
    pub original_permissions: u32,
    /// Marker identity of the quarantine root that stored this payload.
    directory_id: Option<String>,
}

impl QuarantineEntry {
    fn to_json(&self) -> Value {
        // The database retains raw bytes. JSON has no reversible representation for
        // arbitrary Unix filenames, so these fields are display-only; all mutations
        // use the stable database id and therefore never round-trip a lossy path.
        json!({
            "id": self.id,
            "original_path": self.original_path.display(),
            "quarantine_path": self.quarantine_path.display(),
            "threat_name": self.threat_name,
            "detection_date": self.detection_date,
            "file_size": self.file_size,
            "file_hash": self.file_hash,
            "original_permissions": self.original_permissions,
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Status {
    Success,
    FileNotFound,
    PermissionDenied,
    DiskFull,
    DatabaseError,
    EntryNotFound,
    RestoreDestinationExists,
    InvalidRestorePath,
    Error,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct UiCursor {
    anchor_id: i64,
    #[serde(skip_serializing_if = "Option::is_none")]
    after: Option<CursorPosition>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct CursorPosition {
    detection_date: String,
    id: i64,
}

struct UiListRequest {
    limit: usize,
    search: String,
    locale: Locale,
    cursor: Option<UiCursor>,
}

impl Status {
    const fn as_str(self) -> &'static str {
        match self {
            Self::Success => "success",
            Self::FileNotFound => "file_not_found",
            Self::PermissionDenied => "permission_denied",
            Self::DiskFull => "disk_full",
            Self::DatabaseError => "database_error",
            Self::EntryNotFound => "entry_not_found",
            Self::RestoreDestinationExists => "restore_destination_exists",
            Self::InvalidRestorePath => "invalid_restore_path",
            Self::Error => "error",
        }
    }
}

#[derive(Debug)]
struct OperationResult {
    status: Status,
    entry: Option<QuarantineEntry>,
    error_message: Option<String>,
}

impl OperationResult {
    fn success(entry: QuarantineEntry) -> Self {
        Self {
            status: Status::Success,
            entry: Some(entry),
            error_message: None,
        }
    }

    fn failure(status: Status, error_message: impl Into<String>) -> Self {
        Self {
            status,
            entry: None,
            error_message: Some(error_message.into()),
        }
    }

    fn with_entry(
        status: Status,
        entry: QuarantineEntry,
        error_message: impl Into<String>,
    ) -> Self {
        Self {
            status,
            entry: Some(entry),
            error_message: Some(error_message.into()),
        }
    }

    fn into_json(self) -> Value {
        let mut result = serde_json::Map::new();
        result.insert("status".into(), Value::String(self.status.as_str().into()));
        if let Some(entry) = self.entry {
            result.insert("entry".into(), entry.to_json());
        }
        if let Some(error_message) = self.error_message {
            result.insert("error_message".into(), Value::String(error_message));
        }
        Value::Object(result)
    }
}

#[derive(Debug)]
struct FileMove {
    directory_id: Option<String>,
    destination: RawPath,
    file_size: u64,
    file_hash: String,
    original_permissions: u32,
}

#[derive(Debug)]
struct QuarantineManager {
    db_path: PathBuf,
    quarantine_dir: PathBuf,
}

fn is_within_directory(path: &std::path::Path, root: &std::path::Path) -> bool {
    if path == root {
        return false;
    }
    if !path.starts_with(root) {
        return false;
    }
    !path
        .components()
        .any(|component| matches!(component, std::path::Component::ParentDir))
}

#[derive(Default)]
struct QuarantineDatabaseState {
    initialized: Mutex<bool>,
}

impl QuarantineManager {
    fn from_context(ctx: &Context) -> AppResult<Self> {
        let configured = ctx
            .settings()?
            .get("quarantine_directory")
            .and_then(Value::as_str)
            .filter(|value| !value.is_empty())
            .map(expand_path);
        let quarantine_dir =
            match configured {
                Some(path) if is_within_directory(&path, &ctx.paths.data_dir) => path,
                Some(path) => {
                    // Pre-rename settings can still point into the legacy
                    // `~/.local/share/clamui` tree. That tree is migrated into the
                    // new data directory at startup, so map the configured
                    // quarantine location onto the migrated tree instead of
                    // breaking quarantine for upgraded users.
                    let legacy_data = ctx
                        .paths
                        .data_dir
                        .parent()
                        .map(|parent| parent.join("clamui"));
                    match legacy_data.filter(|legacy| is_within_directory(&path, legacy)) {
                        Some(legacy) => {
                            let relative = path
                                .strip_prefix(&legacy)
                                .unwrap_or(std::path::Path::new(""));
                            ctx.paths.data_dir.join(relative)
                        }
                        None => return Err(
                            "Quarantine directory must be inside the Linux Defender data directory"
                                .to_owned(),
                        ),
                    }
                }
                None => ctx.paths.data_dir.join("quarantine"),
            };
        let manager = Self {
            db_path: ctx.paths.data_dir.join("quarantine.db"),
            quarantine_dir,
        };
        // Only quarantining creates the folder. Creating it here would make a
        // renamed or unmounted folder look present and empty, and then a later
        // delete would look like "the payload is gone".
        manager
            .harden_existing_quarantine_dir()
            .map_err(|error| error.to_string())?;
        let database_state = ctx.shared_state(QuarantineDatabaseState::default)?;
        manager.initialize_database(&database_state)?;
        Ok(manager)
    }

    fn ensure_quarantine_dir(&self) -> io::Result<()> {
        fs::create_dir_all(&self.quarantine_dir)?;
        self.harden_quarantine_dir()
    }

    /// Applies the folder hardening only when the folder is there.
    fn harden_existing_quarantine_dir(&self) -> io::Result<()> {
        match self.harden_quarantine_dir() {
            Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(()),
            result => result,
        }
    }

    fn harden_quarantine_dir(&self) -> io::Result<()> {
        // The lexical check in from_context cannot see symlinked ancestors.
        // Canonicalize before using the directory so a configured path cannot
        // escape the data directory through an intermediate symlink.
        let root = self.db_path.parent().ok_or_else(|| {
            io::Error::new(io::ErrorKind::InvalidInput, "quarantine DB has no parent")
        })?;
        let canonical_root = root.canonicalize()?;
        let canonical_dir = self.quarantine_dir.canonicalize()?;
        if canonical_dir == canonical_root || !canonical_dir.starts_with(&canonical_root) {
            return Err(io::Error::new(
                io::ErrorKind::PermissionDenied,
                "Quarantine directory must be inside the Linux Defender data directory",
            ));
        }
        let dir = open_path(
            &canonical_dir,
            libc::O_RDONLY | libc::O_DIRECTORY | libc::O_NOFOLLOW,
            0,
        )?;
        fchmod(dir.as_raw_fd(), QUARANTINE_DIR_MODE)?;
        Ok(())
    }

    fn initialize_database(&self, state: &QuarantineDatabaseState) -> AppResult<()> {
        let mut initialized = state
            .initialized
            .lock()
            .map_err(|_| "quarantine database initialization lock is poisoned".to_owned())?;
        if *initialized {
            return Ok(());
        }
        if let Some(parent) = self.db_path.parent() {
            fs::create_dir_all(parent)
                .map_err(|error| format!("Unable to create quarantine data directory: {error}"))?;
        }
        self.pin_database_file()?;
        let mut connection = self.connection()?;
        connection.execute_batch(
            "PRAGMA journal_mode=WAL;
             PRAGMA foreign_keys=ON;
             CREATE TABLE IF NOT EXISTS quarantine (
                 id INTEGER PRIMARY KEY AUTOINCREMENT,
                 original_path TEXT NOT NULL,
                 quarantine_path TEXT NOT NULL UNIQUE,
                 threat_name TEXT NOT NULL,
                 detection_date TEXT NOT NULL,
                 file_size INTEGER NOT NULL,
                 file_hash TEXT NOT NULL,
                 original_permissions INTEGER NOT NULL DEFAULT 420 CHECK (original_permissions BETWEEN 0 AND 511),
                 directory_id TEXT,
                 state TEXT NOT NULL DEFAULT 'active' CHECK (state IN ('active', 'restored', 'deleted'))
             );
             CREATE INDEX IF NOT EXISTS idx_quarantine_detection_date ON quarantine(detection_date);
             CREATE INDEX IF NOT EXISTS idx_quarantine_original_path ON quarantine(original_path);
             CREATE TABLE IF NOT EXISTS quarantine_roots (
                 path BLOB PRIMARY KEY,
                 directory_id TEXT NOT NULL
             );
             CREATE TABLE IF NOT EXISTS quarantine_pending (
                 quarantine_path TEXT PRIMARY KEY,
                 original_path TEXT NOT NULL,
                 threat_name TEXT NOT NULL,
                 file_size INTEGER NOT NULL,
                 file_hash TEXT NOT NULL,
                 original_permissions INTEGER NOT NULL,
                 directory_id TEXT
             );",
        ).map_err(|error| format!("Unable to initialize quarantine database: {error}"))?;
        let migration = connection
            .transaction_with_behavior(TransactionBehavior::Immediate)
            .map_err(|error| error.to_string())?;
        for table in ["quarantine", "quarantine_pending"] {
            let exists: bool = migration
                .query_row(
                    "SELECT EXISTS(SELECT 1 FROM pragma_table_info(?1) WHERE name = 'directory_id')",
                    [table],
                    |row| row.get(0),
                )
                .map_err(|error| error.to_string())?;
            if !exists {
                migration
                    .execute_batch(&format!("ALTER TABLE {table} ADD COLUMN directory_id TEXT"))
                    .map_err(|error| error.to_string())?;
            }
        }
        migration.commit().map_err(|error| error.to_string())?;
        self.register_known_roots(&mut connection)?;

        let mut has_permissions = false;
        let mut has_state = false;
        let mut statement = connection
            .prepare("PRAGMA table_info(quarantine)")
            .map_err(|error| error.to_string())?;
        let columns = statement
            .query_map([], |row| row.get::<_, String>(1))
            .map_err(|error| error.to_string())?;
        for column in columns {
            match column.map_err(|error| error.to_string())?.as_str() {
                "original_permissions" => has_permissions = true,
                "state" => has_state = true,
                _ => {}
            }
        }
        drop(statement);
        if !has_permissions {
            connection.execute_batch(
                "ALTER TABLE quarantine ADD COLUMN original_permissions INTEGER NOT NULL DEFAULT 420 CHECK (original_permissions BETWEEN 0 AND 511)",
            ).map_err(|error| format!("Unable to migrate quarantine permissions: {error}"))?;
        }
        if !has_state {
            connection.execute_batch(
                "ALTER TABLE quarantine ADD COLUMN state TEXT NOT NULL DEFAULT 'active' CHECK (state IN ('active', 'restored', 'deleted'))",
            ).map_err(|error| format!("Unable to migrate quarantine state: {error}"))?;
        }
        self.reconcile_pending(&mut connection)?;
        *initialized = true;
        Ok(())
    }

    fn pin_database_file(&self) -> AppResult<()> {
        let file = open_path(
            &self.db_path,
            libc::O_RDWR | libc::O_CREAT | libc::O_NOFOLLOW,
            DB_MODE,
        )
        .map_err(|error| format!("Unable to securely create quarantine database: {error}"))?;
        let metadata = file.metadata().map_err(|error| error.to_string())?;
        if !metadata.is_file() {
            return Err("Quarantine database is not a regular file".into());
        }
        fchmod(file.as_raw_fd(), DB_MODE).map_err(|error| error.to_string())?;
        Ok(())
    }

    fn secure_database_files(&self) -> io::Result<()> {
        let wal = sidecar_path(&self.db_path, b"-wal");
        let shm = sidecar_path(&self.db_path, b"-shm");
        for path in [&self.db_path, &wal, &shm] {
            let metadata = match fs::symlink_metadata(path) {
                Ok(metadata) => metadata,
                Err(error) if error.kind() == io::ErrorKind::NotFound => continue,
                Err(error) => return Err(error),
            };
            // Refuse symlinks and other non-files before SQLite can follow one
            // out of the data directory. Checking metadata first also keeps the
            // common case from opening and closing a live SQLite sidecar: POSIX
            // locks are per process and close-on-any-fd, so reopening `-wal` or
            // `-shm` while another connection is live drops that connection's
            // shared-memory lock and can make the next WAL commit die with
            // SIGBUS after another reader resets the file underneath it.
            if !metadata.file_type().is_file() {
                return Err(io::Error::new(
                    io::ErrorKind::PermissionDenied,
                    "quarantine database file is not a regular file",
                ));
            }
            if metadata.mode() & 0o777 == DB_MODE {
                continue;
            }
            let file = open_path(path, libc::O_RDONLY | libc::O_NOFOLLOW, 0)?;
            let opened = file.metadata()?;
            if !opened.file_type().is_file()
                || opened.dev() != metadata.dev()
                || opened.ino() != metadata.ino()
            {
                return Err(io::Error::new(
                    io::ErrorKind::PermissionDenied,
                    "quarantine database file changed while tightening permissions",
                ));
            }
            fchmod(file.as_raw_fd(), DB_MODE)?;
        }
        Ok(())
    }

    fn connection(&self) -> AppResult<Connection> {
        // SQLite resolves sidecar paths itself; refuse a symlinked journal
        // before it can follow one outside the data directory. Existing files
        // already at `DB_MODE` are checked without opening them, so a second
        // connection cannot drop an open connection's POSIX shared-memory lock.
        self.secure_database_files()
            .map_err(|error| format!("Unsafe quarantine database sidecar: {error}"))?;
        let connection = Connection::open_with_flags(
            &self.db_path,
            OpenFlags::SQLITE_OPEN_READ_WRITE
                | OpenFlags::SQLITE_OPEN_CREATE
                | OpenFlags::SQLITE_OPEN_NO_MUTEX,
        )
        .map_err(|error| format!("Unable to open quarantine database: {error}"))?;
        connection
            .busy_timeout(Duration::from_secs(30))
            .map_err(|error| error.to_string())?;
        connection
            .execute_batch("PRAGMA synchronous=FULL; PRAGMA foreign_keys=ON;")
            .map_err(|error| error.to_string())?;
        Ok(connection)
    }

    fn quarantine(&self, ctx: &Context, source: &Path, threat_name: &str) -> OperationResult {
        let source_path = absolute_without_following(source);
        let moved = match self.move_to_quarantine(&source_path, threat_name) {
            Ok(moved) => moved,
            Err(error) => return file_error(ctx, &source_path, error),
        };
        let inserted = (|| -> AppResult<i64> {
            let mut connection = self.connection()?;
            let transaction = connection
                .transaction()
                .map_err(|error| error.to_string())?;
            transaction.execute(
                "INSERT INTO quarantine (original_path, quarantine_path, threat_name, detection_date, file_size, file_hash, original_permissions, directory_id) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8)",
                params![
                    source_path.as_os_str().as_bytes(),
                    &moved.destination.0,
                    crate::common::sanitize_line(threat_name),
                    now_iso(),
                    moved.file_size as i64,
                    &moved.file_hash,
                    (moved.original_permissions & 0o777) as i64,
                    &moved.directory_id,
                ],
            ).map_err(|error| error.to_string())?;
            let id = transaction.last_insert_rowid();
            if let Some(directory_id) = &moved.directory_id {
                let root = self
                    .quarantine_dir
                    .canonicalize()
                    .unwrap_or_else(|_| self.quarantine_dir.clone());
                transaction
                    .execute(
                        "INSERT OR IGNORE INTO quarantine_roots (path, directory_id) VALUES (?1, ?2)",
                        params![root.as_os_str().as_bytes(), directory_id],
                    )
                    .map_err(|error| error.to_string())?;
            }
            transaction
                .execute(
                    "DELETE FROM quarantine_pending WHERE quarantine_path = ?1",
                    params![&moved.destination.0],
                )
                .map_err(|error| error.to_string())?;
            transaction.commit().map_err(|error| error.to_string())?;
            Ok(id)
        })();
        match inserted {
            Ok(id) => match self.get_entry(id) {
                Ok(Some(entry)) => OperationResult::success(entry),
                Ok(None) => OperationResult::failure(
                    Status::DatabaseError,
                    crate::i18n::translate(
                        ctx,
                        "Quarantine metadata was written but could not be read",
                    ),
                ),
                Err(error) => OperationResult::failure(Status::DatabaseError, error),
            },
            Err(_error) => {
                let rollback = self.restore_payload(
                    &moved.destination.as_path(),
                    &source_path,
                    moved.original_permissions,
                    &moved.file_hash,
                    moved.directory_id.as_deref(),
                );
                let message = match rollback {
                    Ok(()) => {
                        if let Ok(connection) = self.connection() {
                            let _ = connection.execute(
                                "DELETE FROM quarantine_pending WHERE quarantine_path = ?1",
                                params![&moved.destination.0],
                            );
                        }
                        crate::i18n::translate(ctx, "Failed to record quarantine entry in database. File has been restored to original location.")
                    }
                    Err(rollback_error) => interpolate(
                        crate::i18n::translate(
                            ctx,
                            // Translators: Preserve `{error}` as a localized failure description and `{path}` as a user-provided file path.
                            "Failed to record quarantine entry in database. Rollback also failed: {error}. File may be orphaned at: {path}",
                        ),
                        &[
                            ("error", restore_error_message(ctx, &rollback_error)),
                            ("path", moved.destination.display()),
                        ],
                    ),
                };
                OperationResult::failure(Status::DatabaseError, message)
            }
        }
    }

    fn restore(&self, ctx: &Context, id: i64) -> OperationResult {
        let entry = match self.get_entry(id) {
            Ok(Some(entry)) => entry,
            Ok(None) => {
                return OperationResult::failure(
                    Status::EntryNotFound,
                    interpolate(
                        crate::i18n::translate(ctx, "Quarantine entry not found: {id}"),
                        &[("id", id.to_string())],
                    ),
                )
            }
            Err(error) => return OperationResult::failure(Status::DatabaseError, error),
        };
        let payload = entry.quarantine_path.as_path();
        if let Err(error) = self.validate_quarantine_path(&payload, entry.directory_id.as_deref()) {
            return OperationResult::with_entry(Status::Error, entry, error.to_string());
        }
        if let Err(error) = self.restore_payload(
            &payload,
            &entry.original_path.as_path(),
            entry.original_permissions,
            &entry.file_hash,
            entry.directory_id.as_deref(),
        ) {
            let status = restore_error_status(&error);
            return OperationResult::with_entry(status, entry, restore_error_message(ctx, &error));
        }
        match self.remove_entry(id) {
            Ok(true) => OperationResult::success(entry),
            Ok(false) | Err(_) => OperationResult::with_entry(
                Status::DatabaseError,
                entry,
                crate::i18n::translate(ctx, "File restored successfully, but the database entry could not be removed. It may still appear in the list until cleaned up."),
            ),
        }
    }

    fn delete(&self, ctx: &Context, id: i64) -> OperationResult {
        let entry = match self.get_entry(id) {
            Ok(Some(entry)) => entry,
            Ok(None) => {
                return OperationResult::failure(
                    Status::EntryNotFound,
                    interpolate(
                        crate::i18n::translate(ctx, "Quarantine entry not found: {id}"),
                        &[("id", id.to_string())],
                    ),
                )
            }
            Err(error) => return OperationResult::failure(Status::DatabaseError, error),
        };
        if let Err(error) = self.delete_payload(
            &entry.quarantine_path.as_path(),
            entry.directory_id.as_deref(),
        ) {
            // A crash between restore and DB removal leaves metadata behind
            // with no payload. Treat that as a successful delete so the user
            // can clear the stale entry instead of being stuck forever.
            // Only a payload that is really gone may be dropped. `NotFound` from
            // a missing quarantine folder is not proof: the folder may be an
            // unmounted volume that still holds the quarantined file, so the
            // entry must survive until the folder is back.
            if error.kind() != io::ErrorKind::NotFound
                || !self.payload_gone_from_verified_root(id, &entry.quarantine_path.as_path())
            {
                return OperationResult::with_entry(file_status(&error), entry, error.to_string());
            }
        }
        match self.remove_entry(id) {
            Ok(true) => OperationResult::success(entry),
            Ok(false) | Err(_) => OperationResult::with_entry(
                Status::DatabaseError,
                entry,
                crate::i18n::translate(ctx, "File deleted successfully, but the database entry could not be removed. It may still appear in the list until cleaned up."),
            ),
        }
    }

    fn list(&self) -> AppResult<Vec<QuarantineEntry>> {
        self.maybe_cleanup_orphans();
        let connection = self.connection()?;
        let mut statement = connection.prepare(
            "SELECT id, original_path, quarantine_path, threat_name, detection_date, file_size, file_hash, original_permissions, directory_id FROM quarantine ORDER BY detection_date DESC",
        ).map_err(|error| error.to_string())?;
        let rows = statement
            .query_map([], entry_from_row)
            .map_err(|error| error.to_string())?;
        rows.collect::<Result<Vec<_>, _>>()
            .map_err(|error| error.to_string())
    }

    fn statistics(&self) -> AppResult<(u64, u64)> {
        let connection = self.connection()?;
        connection
            .query_row(
                "SELECT COUNT(*), COALESCE(SUM(file_size), 0) FROM quarantine",
                [],
                |row| Ok((row.get::<_, i64>(0)? as u64, row.get::<_, i64>(1)? as u64)),
            )
            .map_err(|error| error.to_string())
    }

    /// Re-scans quarantined payloads against the current signature set without
    /// moving or copying them. A payload that is no longer detected is likely a
    /// false positive and can be restored by the user.
    fn rescan(&self, ids: Option<&[i64]>) -> AppResult<Value> {
        let binary = crate::host::host_binary("clamscan")
            .ok_or_else(|| "clamscan executable not found".to_owned())?;
        let mut results = Vec::new();
        let (mut detected, mut clean, mut errors) = (0_u64, 0_u64, 0_u64);
        for entry in self.list()? {
            if ids.is_some_and(|ids| !ids.contains(&entry.id)) {
                continue;
            }
            let payload = entry.quarantine_path.as_path();
            if let Err(error) =
                self.validate_quarantine_path(&payload, entry.directory_id.as_deref())
            {
                errors += 1;
                results.push(serde_json::json!({
                    "id": entry.id,
                    "status": "integrity_failed",
                    "detail": error.to_string(),
                }));
                continue;
            }
            let (status, detail) = match verify_hash(&payload, &entry.file_hash) {
                Err(_) => {
                    errors += 1;
                    (
                        "integrity_failed",
                        "Quarantined payload does not match its recorded hash".to_owned(),
                    )
                }
                Ok(()) => {
                    let args = vec![
                        OsString::from("--no-summary"),
                        OsString::from("--stdout"),
                        payload.as_os_str().to_owned(),
                    ];
                    match crate::host::run_host_os(&binary, &args, Some(300)) {
                        Ok(output) => {
                            let stdout = String::from_utf8_lossy(&output.stdout);
                            if output.status.code() == Some(1) {
                                detected += 1;
                                (
                                    "detected",
                                    crate::common::sanitize_line(
                                        stdout
                                            .lines()
                                            .find(|line| line.contains("FOUND"))
                                            .map(str::trim)
                                            .unwrap_or("Threat still detected"),
                                    ),
                                )
                            } else if output.status.success() {
                                clean += 1;
                                ("clean", String::new())
                            } else {
                                errors += 1;
                                (
                                    "error",
                                    crate::common::sanitize_line(
                                        String::from_utf8_lossy(&output.stderr).trim(),
                                    ),
                                )
                            }
                        }
                        Err(error) => {
                            errors += 1;
                            ("error", error)
                        }
                    }
                }
            };
            results.push(json!({
                "id": entry.id,
                "threat_name": entry.threat_name,
                "file_hash": entry.file_hash,
                "status": status,
                "detail": detail,
            }));
        }
        Ok(json!({
            "results": results,
            "detected": detected,
            "clean": clean,
            "errors": errors,
        }))
    }

    fn list_ui(&self, request: UiListRequest) -> AppResult<Value> {
        self.maybe_cleanup_orphans();
        let mut connection = self.connection()?;
        let transaction = connection
            .transaction_with_behavior(TransactionBehavior::Deferred)
            .map_err(|error| error.to_string())?;
        let (entry_count, total_size) = transaction
            .query_row(
                "SELECT COUNT(*), COALESCE(SUM(file_size), 0) FROM quarantine",
                [],
                |row| Ok((row.get::<_, i64>(0)? as u64, row.get::<_, i64>(1)? as u64)),
            )
            .map_err(|error| error.to_string())?;
        let newest_id = transaction
            .query_row("SELECT MAX(id) FROM quarantine", [], |row| {
                row.get::<_, Option<i64>>(0)
            })
            .map_err(|error| error.to_string())?;
        let cursor = if entry_count == 0 {
            None
        } else {
            request.cursor.or_else(|| {
                newest_id.map(|anchor_id| UiCursor {
                    anchor_id,
                    after: None,
                })
            })
        };
        let Some(cursor) = cursor else {
            transaction.commit().map_err(|error| error.to_string())?;
            return Ok(json!({
                "entries": [],
                "total_size": total_size,
                "entry_count": entry_count,
                "matched_count": 0,
                "cursor": Value::Null,
                "next_cursor": Value::Null,
            }));
        };

        let (mut entries, matched_count) = if request.search.is_empty() {
            let matched_count = transaction
                .query_row(
                    "SELECT COUNT(*) FROM quarantine WHERE id <= ?1",
                    [cursor.anchor_id],
                    |row| row.get::<_, i64>(0),
                )
                .map_err(|error| error.to_string())? as u64;
            let mut entries = Vec::with_capacity(request.limit + 1);
            match &cursor.after {
                Some(after) => {
                    let mut statement = transaction.prepare(
                        "SELECT id, original_path, quarantine_path, threat_name, detection_date, file_size, file_hash, original_permissions, directory_id
                         FROM quarantine
                         WHERE id <= ?1 AND (detection_date < ?2 OR (detection_date = ?2 AND id < ?3))
                         ORDER BY detection_date DESC, id DESC
                         LIMIT ?4",
                    ).map_err(|error| error.to_string())?;
                    let mut rows = statement
                        .query(params![
                            cursor.anchor_id,
                            &after.detection_date,
                            after.id,
                            (request.limit + 1) as i64
                        ])
                        .map_err(|error| error.to_string())?;
                    while let Some(row) = rows.next().map_err(|error| error.to_string())? {
                        entries.push(entry_from_row(row).map_err(|error| error.to_string())?);
                    }
                }
                None => {
                    let mut statement = transaction.prepare(
                        "SELECT id, original_path, quarantine_path, threat_name, detection_date, file_size, file_hash, original_permissions, directory_id
                         FROM quarantine
                         WHERE id <= ?1
                         ORDER BY detection_date DESC, id DESC
                         LIMIT ?2",
                    ).map_err(|error| error.to_string())?;
                    let mut rows = statement
                        .query(params![cursor.anchor_id, (request.limit + 1) as i64])
                        .map_err(|error| error.to_string())?;
                    while let Some(row) = rows.next().map_err(|error| error.to_string())? {
                        entries.push(entry_from_row(row).map_err(|error| error.to_string())?);
                    }
                }
            }
            (entries, matched_count)
        } else {
            let mapper = CaseMapper::new();
            let needle = mapper.lowercase_to_string(&request.search, &request.locale.id);
            let mut entries = Vec::with_capacity(request.limit + 1);
            let mut matched_count = 0_u64;
            let mut statement = transaction.prepare(
                "SELECT id, original_path, quarantine_path, threat_name, detection_date, file_size, file_hash, original_permissions, directory_id
                 FROM quarantine
                 WHERE id <= ?1
                 ORDER BY detection_date DESC, id DESC",
            ).map_err(|error| error.to_string())?;
            let mut rows = statement
                .query([cursor.anchor_id])
                .map_err(|error| error.to_string())?;
            while let Some(row) = rows.next().map_err(|error| error.to_string())? {
                let entry = entry_from_row(row).map_err(|error| error.to_string())?;
                let threat_matches = mapper
                    .lowercase_to_string(&entry.threat_name, &request.locale.id)
                    .contains(needle.as_ref());
                let path_matches = if threat_matches {
                    false
                } else {
                    let original_path = entry.original_path.display();
                    mapper
                        .lowercase_to_string(&original_path, &request.locale.id)
                        .contains(needle.as_ref())
                };
                if !threat_matches && !path_matches {
                    continue;
                }
                matched_count += 1;
                let is_after_cursor = match cursor.after.as_ref() {
                    Some(after) => entry_precedes_cursor(&entry, after),
                    None => true,
                };
                if is_after_cursor && entries.len() < request.limit + 1 {
                    entries.push(entry);
                }
            }
            (entries, matched_count)
        };
        let has_next = entries.len() > request.limit;
        if has_next {
            entries.pop();
        }
        let current_cursor = encode_cursor(&cursor)?;
        let next_cursor = if has_next {
            entries
                .last()
                .map(|entry| {
                    encode_cursor(&UiCursor {
                        anchor_id: cursor.anchor_id,
                        after: Some(CursorPosition {
                            detection_date: entry.detection_date.clone(),
                            id: entry.id,
                        }),
                    })
                })
                .transpose()?
        } else {
            None
        };
        transaction.commit().map_err(|error| error.to_string())?;
        Ok(json!({
            "entries": entries.into_iter().map(|entry| entry.to_json()).collect::<Vec<_>>(),
            "total_size": total_size,
            "entry_count": entry_count,
            "matched_count": matched_count,
            "cursor": current_cursor,
            "next_cursor": next_cursor,
        }))
    }

    fn get_entry(&self, id: i64) -> AppResult<Option<QuarantineEntry>> {
        let connection = self.connection()?;
        let mut statement = connection.prepare(
            "SELECT id, original_path, quarantine_path, threat_name, detection_date, file_size, file_hash, original_permissions, directory_id FROM quarantine WHERE id = ?1",
        ).map_err(|error| error.to_string())?;
        match statement.query_row([id], entry_from_row) {
            Ok(entry) => Ok(Some(entry)),
            Err(rusqlite::Error::QueryReturnedNoRows) => Ok(None),
            Err(error) => Err(error.to_string()),
        }
    }

    fn remove_entry(&self, id: i64) -> AppResult<bool> {
        let connection = self.connection()?;
        Ok(connection
            .execute("DELETE FROM quarantine WHERE id = ?1", [id])
            .map_err(|error| error.to_string())?
            > 0)
    }

    fn reconcile_pending(&self, connection: &mut Connection) -> AppResult<()> {
        let mut statement = connection.prepare(
            "SELECT quarantine_path, original_path, threat_name, file_size, file_hash, original_permissions, directory_id FROM quarantine_pending",
        ).map_err(|error| error.to_string())?;
        let pending = statement
            .query_map([], |row| {
                Ok((
                    RawPath(row.get::<_, Vec<u8>>(0)?),
                    RawPath(row.get::<_, Vec<u8>>(1)?),
                    row.get::<_, String>(2)?,
                    row.get::<_, i64>(3)?,
                    row.get::<_, String>(4)?,
                    row.get::<_, i64>(5)?,
                    row.get::<_, Option<String>>(6)?,
                ))
            })
            .map_err(|error| error.to_string())?
            .collect::<Result<Vec<_>, _>>()
            .map_err(|error| error.to_string())?;
        drop(statement);
        for (payload, original, threat, size, hash, permissions, directory_id) in pending {
            if !matches!(fs::symlink_metadata(original.as_path()), Err(error) if error.kind() == io::ErrorKind::NotFound)
            {
                continue;
            }
            if self
                .validate_quarantine_path(&payload.as_path(), None)
                .is_err()
                || verify_hash(&payload.as_path(), &hash).is_err()
            {
                continue;
            }
            let transaction = connection
                .unchecked_transaction()
                .map_err(|error| error.to_string())?;
            transaction.execute(
                "INSERT OR IGNORE INTO quarantine (original_path, quarantine_path, threat_name, detection_date, file_size, file_hash, original_permissions, directory_id) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8)",
                params![&original.0, &payload.0, threat, now_iso(), size, hash, permissions, &directory_id],
            ).map_err(|error| error.to_string())?;
            transaction
                .execute(
                    "DELETE FROM quarantine_pending WHERE quarantine_path = ?1",
                    params![&payload.0],
                )
                .map_err(|error| error.to_string())?;
            transaction.commit().map_err(|error| error.to_string())?;
        }
        Ok(())
    }

    fn add_pending(&self, source: &Path, moved: &FileMove, threat_name: &str) -> AppResult<()> {
        let connection = self.connection()?;
        connection.execute(
            "INSERT INTO quarantine_pending (quarantine_path, original_path, threat_name, file_size, file_hash, original_permissions, directory_id) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7)",
            params![&moved.destination.0, source.as_os_str().as_bytes(), crate::common::sanitize_line(threat_name), moved.file_size as i64, &moved.file_hash, moved.original_permissions as i64, &moved.directory_id],
        ).map_err(|error| error.to_string())?;
        Ok(())
    }

    fn move_to_quarantine(&self, source: &Path, threat_name: &str) -> Result<FileMove, io::Error> {
        self.ensure_quarantine_dir()?;
        let source_parent = pin_parent(source)?;
        let mut source_file = open_at(
            source_parent.directory.as_raw_fd(),
            &source_parent.name,
            libc::O_RDONLY | libc::O_NOFOLLOW,
            0,
        )?;
        let source_metadata = source_file.metadata()?;
        if !source_metadata.is_file() {
            return Err(io::Error::other("Source is not a regular file"));
        }
        let file_size = source_metadata.len();
        if available_space(&self.quarantine_dir)? < file_size.saturating_add(SPACE_RESERVE) {
            return Err(io::Error::from_raw_os_error(libc::ENOSPC));
        }
        let destination = self
            .quarantine_dir
            .join(OsString::from_vec(quarantine_name(source)));
        let destination_parent = pin_parent(&destination)?;
        let mut destination_file = open_at(
            destination_parent.directory.as_raw_fd(),
            &destination_parent.name,
            libc::O_WRONLY | libc::O_CREAT | libc::O_EXCL | libc::O_NOFOLLOW,
            QUARANTINE_FILE_MODE,
        )?;
        let hash = match copy_hash_fsync(
            &mut source_file,
            &mut destination_file,
            QUARANTINE_FILE_MODE,
        ) {
            Ok(hash) => hash,
            Err(error) => {
                let _ = unlink_name(
                    destination_parent.directory.as_raw_fd(),
                    &destination_parent.name,
                );
                return Err(error);
            }
        };
        drop(destination_file);
        destination_parent.directory.sync_all()?;
        let moved = FileMove {
            // The identity of the folder that actually holds this payload. A
            // recreated empty directory at the same path has a different one,
            // so it cannot justify dropping the database record later.
            directory_id: self.ensure_directory_id().ok(),
            destination: RawPath::from_path(&destination),
            file_size,
            file_hash: hash,
            original_permissions: source_metadata.mode() as u32 & 0o777,
        };
        if let Err(error) = self.add_pending(source, &moved, threat_name) {
            let _ = unlink_name(
                destination_parent.directory.as_raw_fd(),
                &destination_parent.name,
            );
            return Err(io::Error::other(error));
        }
        ensure_name_identity(&source_parent, &source_metadata)?;
        unlink_name(source_parent.directory.as_raw_fd(), &source_parent.name)?;
        source_parent.directory.sync_all()?;
        Ok(moved)
    }

    fn restore_payload(
        &self,
        payload: &Path,
        destination: &Path,
        permissions: u32,
        expected_hash: &str,
        directory_id: Option<&str>,
    ) -> Result<(), io::Error> {
        self.validate_quarantine_path(payload, directory_id)?;
        let destination = absolute_without_following(destination);
        validate_restore_path(&destination)?;
        let payload_parent = pin_parent(payload)?;
        let mut source = open_at(
            payload_parent.directory.as_raw_fd(),
            &payload_parent.name,
            libc::O_RDONLY | libc::O_NOFOLLOW,
            0,
        )?;
        let source_metadata = source.metadata()?;
        if !source_metadata.is_file() {
            return Err(io::Error::other("Quarantined path is not a regular file"));
        }
        let (parent, name) = open_destination_parent(&destination)?;
        let mode = permissions & 0o777;
        let mut target = open_at(
            parent.as_raw_fd(),
            &name,
            libc::O_WRONLY | libc::O_CREAT | libc::O_EXCL | libc::O_NOFOLLOW,
            mode,
        )?;
        let hash = match copy_hash_fsync(&mut source, &mut target, mode) {
            Ok(hash) => hash,
            Err(error) => {
                drop(target);
                let _ = unlink_name(parent.as_raw_fd(), &name);
                return Err(error);
            }
        };
        drop(target);
        if hash != expected_hash {
            let _ = unlink_name(parent.as_raw_fd(), &name);
            // Persist the removal so a tampered copy cannot reappear after a crash.
            parent.sync_all()?;
            return Err(io::Error::other(HashMismatch));
        }
        parent.sync_all()?;
        ensure_name_identity(&payload_parent, &source_metadata)?;
        unlink_name(payload_parent.directory.as_raw_fd(), &payload_parent.name)?;
        payload_parent.directory.sync_all()
    }

    fn delete_payload(&self, payload: &Path, directory_id: Option<&str>) -> Result<(), io::Error> {
        self.validate_quarantine_path(payload, directory_id)?;
        let parent = pin_parent(payload)?;
        let file = open_at(
            parent.directory.as_raw_fd(),
            &parent.name,
            libc::O_RDONLY | libc::O_NOFOLLOW,
            0,
        )?;
        let metadata = file.metadata()?;
        if !metadata.is_file() {
            return Err(io::Error::other("Quarantined path is not a regular file"));
        }
        fchmod(file.as_raw_fd(), 0)?;
        ensure_name_identity(&parent, &metadata)?;
        unlink_name(parent.directory.as_raw_fd(), &parent.name)?;
        parent.directory.sync_all()
    }

    /// The folder's own identity, written into its marker when a payload is
    /// quarantined.
    ///
    /// A bare random id is not enough on its own: copying the marker to a
    /// replacement folder would copy the id too. The marker therefore binds
    /// that id to this directory's device and inode. A copied marker, an empty
    /// stand-in after an unmount, or a folder from before this format keeps
    /// the entry instead of treating the missing payload as proof it is gone.
    fn directory_identity(&self) -> io::Result<DirectoryIdentity> {
        directory_identity_at(&self.quarantine_dir)
    }

    fn read_directory_marker(&self) -> io::Result<String> {
        read_directory_marker_at(&self.quarantine_dir)
    }

    fn write_directory_marker(&self, value: &str) -> io::Result<()> {
        let path = self.quarantine_dir.join(DIRECTORY_ID_MARKER);
        let mut options = OpenOptions::new();
        options
            .write(true)
            .create(true)
            .truncate(true)
            .mode(DB_MODE)
            .custom_flags(libc::O_NOFOLLOW);
        let mut file = options.open(&path)?;
        file.write_all(value.as_bytes())?;
        file.sync_all()?;
        fchmod(file.as_raw_fd(), DB_MODE)
    }

    fn ensure_directory_id(&self) -> io::Result<String> {
        let identity = self.directory_identity()?;
        match self.read_directory_marker() {
            Ok(value) => {
                if let Some((id, stored)) = parse_directory_marker(&value) {
                    if stored == identity {
                        return Ok(id);
                    }
                }
            }
            Err(error) if error.kind() == io::ErrorKind::NotFound => {}
            Err(error) => return Err(error),
        }
        let id = uuid::Uuid::new_v4().to_string();
        self.write_directory_marker(&format!(
            "{DIRECTORY_MARKER_VERSION} {id} {} {}",
            identity.device, identity.inode
        ))?;
        self.harden_quarantine_dir()?;
        Ok(id)
    }

    /// Backfill the trusted-root table from entries created before the table
    /// existed. A root is only recorded when it is inside this data directory
    /// and its current marker still proves the stored directory identity.
    fn register_known_roots(&self, connection: &mut Connection) -> AppResult<()> {
        let Some(data_root) = self
            .db_path
            .parent()
            .and_then(|path| path.canonicalize().ok())
        else {
            return Ok(());
        };
        let mut statement = connection
            .prepare(
                "SELECT quarantine_path, directory_id FROM quarantine WHERE directory_id IS NOT NULL
                 UNION SELECT quarantine_path, directory_id FROM quarantine_pending WHERE directory_id IS NOT NULL",
            )
            .map_err(|error| error.to_string())?;
        let candidates = statement
            .query_map([], |row| {
                Ok((RawPath(value_bytes(row, 0)?), row.get::<_, String>(1)?))
            })
            .map_err(|error| error.to_string())?
            .collect::<Result<Vec<_>, _>>()
            .map_err(|error| error.to_string())?;
        drop(statement);
        for (payload, directory_id) in candidates {
            let Some(root) = payload.as_path().parent().map(Path::to_path_buf) else {
                continue;
            };
            let Ok(canonical_root) = root.canonicalize() else {
                continue;
            };
            if canonical_root == data_root
                || !canonical_root.starts_with(&data_root)
                || current_directory_id_at(&canonical_root).as_deref()
                    != Some(directory_id.as_str())
            {
                continue;
            }
            connection
                .execute(
                    "INSERT OR IGNORE INTO quarantine_roots (path, directory_id) VALUES (?1, ?2)",
                    params![canonical_root.as_os_str().as_bytes(), directory_id],
                )
                .map_err(|error| error.to_string())?;
        }
        Ok(())
    }

    fn trusted_root_contains(
        &self,
        data_root: &Path,
        directory_id: &str,
        candidate: &Path,
    ) -> io::Result<bool> {
        let connection = self.connection().map_err(io::Error::other)?;
        let mut statement = connection
            .prepare("SELECT path FROM quarantine_roots WHERE directory_id = ?1")
            .map_err(io::Error::other)?;
        let roots = statement
            .query_map([directory_id], |row| value_bytes(row, 0))
            .map_err(io::Error::other)?
            .collect::<Result<Vec<_>, _>>()
            .map_err(io::Error::other)?;
        Ok(roots.into_iter().any(|bytes| {
            let root = PathBuf::from(OsString::from_vec(bytes));
            let Ok(canonical_root) = root.canonicalize() else {
                return false;
            };
            canonical_root != data_root
                && canonical_root.starts_with(data_root)
                && candidate.starts_with(&canonical_root)
                && candidate != canonical_root
                && current_directory_id_at(&canonical_root).as_deref() == Some(directory_id)
        }))
    }

    /// Whether a missing payload may drop the record: only when the folder that
    /// holds it is the same one the payload was quarantined into. A missing
    /// folder, a copied marker, or an empty stand-in after an unmount keeps
    /// the entry.
    fn payload_gone_from_verified_root(&self, id: i64, payload: &Path) -> bool {
        let stored = self.connection().ok().and_then(|connection| {
            connection
                .query_row(
                    "SELECT directory_id FROM quarantine WHERE id = ?1",
                    [id],
                    |row| row.get::<_, Option<String>>(0),
                )
                .ok()
                .flatten()
        });
        let Some(stored) = stored else {
            return false;
        };
        let Some(data_root) = self
            .db_path
            .parent()
            .and_then(|path| path.canonicalize().ok())
        else {
            return false;
        };
        let Some(root) = payload.parent().and_then(|path| path.canonicalize().ok()) else {
            return false;
        };
        root != data_root
            && root.starts_with(&data_root)
            && current_directory_id_at(&root).as_deref() == Some(stored.as_str())
            && !payload.exists()
    }

    fn validate_quarantine_path(
        &self,
        payload: &Path,
        directory_id: Option<&str>,
    ) -> Result<(), io::Error> {
        let data_root = self
            .db_path
            .parent()
            .ok_or_else(|| io::Error::other("quarantine database has no parent"))?
            .canonicalize()?;
        let candidate = payload.canonicalize()?;
        if candidate == data_root || !candidate.starts_with(&data_root) {
            return Err(io::Error::new(
                io::ErrorKind::PermissionDenied,
                "Path is not inside quarantine directory",
            ));
        }
        if let Ok(current) = self.quarantine_dir.canonicalize() {
            if candidate != current && candidate.starts_with(&current) {
                return Ok(());
            }
        }
        if let Some(directory_id) = directory_id {
            if self.trusted_root_contains(&data_root, directory_id, &candidate)? {
                return Ok(());
            }
        }
        Err(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "Path is not inside quarantine directory",
        ))
    }

    fn old_entries(&self, days: i64) -> AppResult<(Vec<QuarantineEntry>, u64)> {
        // A crafted i64 must never wrap the day multiplier into a tiny value
        // and make the cutoff delete nearly the whole quarantine.
        let seconds = (days.max(0) as u64).saturating_mul(86_400);
        let cutoff = unix_timestamp().saturating_sub(seconds);
        let connection = self.connection()?;
        // Compare in Rust, not in SQL: a legacy row holds the local clock with
        // no offset, and string comparison against a UTC cutoff is wrong by
        // the zone offset (and refuses to account for DST at all).
        let mut statement = connection.prepare(
            "SELECT id, original_path, quarantine_path, threat_name, detection_date, file_size, file_hash, original_permissions, directory_id FROM quarantine ORDER BY detection_date ASC",
        ).map_err(|error| error.to_string())?;
        let rows = statement
            .query_map([], entry_from_row)
            .map_err(|error| error.to_string())?;
        let entries = rows
            .collect::<Result<Vec<_>, _>>()
            .map_err(|error| error.to_string())?;
        drop(statement);
        drop(connection);
        let mut old = Vec::new();
        for entry in entries {
            // An unplaceable reading (a local time the zone skipped or repeated)
            // is never treated as old, so cleanup cannot delete a fresh entry.
            let Some(detected) = detection_epoch(&entry.detection_date) else {
                continue;
            };
            if detected >= 0 && (detected as u64) < cutoff {
                old.push(entry);
            }
        }
        Ok((old, cutoff))
    }

    fn cleanup_preview(&self, days: i64) -> AppResult<Value> {
        let (entries, cutoff) = self.old_entries(days)?;
        let total_size = entries.iter().map(|entry| entry.file_size).sum::<u64>();
        let cutoff_text = i64::try_from(cutoff)
            .ok()
            .and_then(|value| jiff::Timestamp::from_second(value).ok())
            .map(|timestamp| timestamp.to_string())
            .unwrap_or_default();
        Ok(json!({
            "days": days,
            "count": entries.len() as u64,
            "total_size": total_size,
            "cutoff": cutoff_text,
        }))
    }

    fn cleanup_old(&self, days: i64) -> AppResult<u64> {
        let (entries, _) = self.old_entries(days)?;
        let mut removed = 0;
        for entry in entries {
            if self
                .delete_payload(
                    &entry.quarantine_path.as_path(),
                    entry.directory_id.as_deref(),
                )
                .is_ok()
                && self.remove_entry(entry.id)?
            {
                removed += 1;
            }
        }
        Ok(removed)
    }

    fn maybe_cleanup_orphans(&self) {
        let now = unix_timestamp();
        let previous = LAST_CLEANUP_CHECK.load(Ordering::Relaxed);
        if now.saturating_sub(previous) < CLEANUP_CHECK_THROTTLE.as_secs()
            || LAST_CLEANUP_CHECK
                .compare_exchange(previous, now, Ordering::Relaxed, Ordering::Relaxed)
                .is_err()
        {
            return;
        }
        let marker = self
            .db_path
            .parent()
            .unwrap_or_else(|| Path::new("."))
            .join(".last_orphan_cleanup");
        let last_cleanup = fs::read_to_string(&marker)
            .ok()
            .and_then(|value| value.trim().parse::<u64>().ok())
            .unwrap_or(0);
        if now.saturating_sub(last_cleanup) < CLEANUP_INTERVAL.as_secs() {
            return;
        }
        if self.cleanup_orphans().is_ok() {
            let _ = write_marker(&marker, now);
        }
    }

    fn cleanup_orphans(&self) -> AppResult<u64> {
        // ENOENT does not establish that historical storage is available: an
        // unmounted quarantine volume presents the same way. Preserve metadata
        // until an explicit deletion has removed the pinned payload.
        Ok(0)
    }
}

pub fn dispatch(ctx: &Context, action: &str, args: Value) -> AppResult<Value> {
    let manager = QuarantineManager::from_context(ctx)?;
    match action {
        "quarantine" => {
            let path = path_from_wire(required_string(&args, "path")?)?;
            let threat_name = required_string(&args, "threat_name")?;
            Ok(manager.quarantine(ctx, &path, threat_name).into_json())
        }
        "restore" => Ok(manager.restore(ctx, required_id(&args)?).into_json()),
        "delete" => Ok(manager.delete(ctx, required_id(&args)?).into_json()),
        "list" if args.get("schema").and_then(Value::as_str) == Some("ui") => {
            manager.list_ui(parse_ui_list_request(&args)?)
        }
        "list" => {
            let entries = manager.list()?;
            let (entry_count, total_size) = manager.statistics()?;
            Ok(json!({
                "entries": entries.into_iter().map(|entry| entry.to_json()).collect::<Vec<_>>(),
                "total_size": total_size,
                "entry_count": entry_count,
            }))
        }
        "rescan" => {
            let ids = match args.get("ids") {
                None | Some(Value::Null) => None,
                Some(Value::Array(values)) => Some(
                    values
                        .iter()
                        .map(|value| {
                            value
                                .as_i64()
                                .ok_or_else(|| "quarantine.rescan ids must be integers".to_owned())
                        })
                        .collect::<AppResult<Vec<_>>>()?,
                ),
                Some(_) => return Err("quarantine.rescan ids must be an array".into()),
            };
            manager.rescan(ids.as_deref())
        }
        "statistics" => {
            let (entry_count, total_size) = manager.statistics()?;
            Ok(json!({"entry_count": entry_count, "total_size": total_size}))
        }
        "cleanup" => {
            let days = args.get("days").and_then(Value::as_i64).unwrap_or(30);
            if days < 0 {
                return Err("quarantine.cleanup days must be non-negative".into());
            }
            Ok(json!({"removed": manager.cleanup_old(days)?}))
        }
        "cleanup_preview" => {
            let days = args.get("days").and_then(Value::as_i64).unwrap_or(30);
            if days < 0 {
                return Err("quarantine.cleanup_preview days must be non-negative".into());
            }
            manager.cleanup_preview(days)
        }
        _ => Err(format!("Unknown quarantine action: {action}")),
    }
}

fn required_string<'a>(args: &'a Value, key: &str) -> AppResult<&'a str> {
    args.get(key)
        .and_then(Value::as_str)
        .filter(|value| !value.is_empty())
        .ok_or_else(|| format!("quarantine.{key} must be a non-empty string"))
}

fn required_id(args: &Value) -> AppResult<i64> {
    args.get("id")
        .and_then(Value::as_i64)
        .filter(|id| *id > 0)
        .ok_or_else(|| "quarantine id must be a positive integer".into())
}

fn parse_ui_list_request(args: &Value) -> AppResult<UiListRequest> {
    let limit = match args.get("limit") {
        None => 20,
        Some(value) => value
            .as_u64()
            .filter(|limit| (1..=100).contains(limit))
            .ok_or_else(|| "quarantine.list limit must be an integer from 1 to 100".to_owned())?
            as usize,
    };
    let search = match args.get("search") {
        None => String::new(),
        Some(value) => value
            .as_str()
            .ok_or_else(|| "quarantine.list search must be a string".to_owned())?
            .to_owned(),
    };
    let locale_text = match args.get("search_locale") {
        None => "und",
        Some(value) => value
            .as_str()
            .ok_or_else(|| "quarantine.list search_locale must be a string".to_owned())?,
    };
    let locale = locale_text
        .parse::<Locale>()
        .map_err(|_| "quarantine.list search_locale must be a valid locale".to_owned())?;
    let cursor = match args.get("cursor") {
        None | Some(Value::Null) => None,
        Some(Value::String(value)) => Some(decode_cursor(value)?),
        Some(_) => return Err("quarantine.list cursor must be a string or null".into()),
    };
    Ok(UiListRequest {
        limit,
        search,
        locale,
        cursor,
    })
}

fn decode_cursor(value: &str) -> AppResult<UiCursor> {
    let bytes = BASE64_URL_SAFE_NO_PAD
        .decode(value)
        .map_err(|_| "quarantine.list cursor must be a valid cursor".to_owned())?;
    let cursor = serde_json::from_slice::<UiCursor>(&bytes)
        .map_err(|_| "quarantine.list cursor must be a valid cursor".to_owned())?;
    if cursor.anchor_id <= 0
        || cursor.after.as_ref().is_some_and(|after| {
            after.id <= 0 || after.id > cursor.anchor_id || after.detection_date.is_empty()
        })
    {
        return Err("quarantine.list cursor must be a valid cursor".into());
    }
    Ok(cursor)
}

fn encode_cursor(cursor: &UiCursor) -> AppResult<String> {
    let bytes = serde_json::to_vec(cursor).map_err(|error| error.to_string())?;
    Ok(BASE64_URL_SAFE_NO_PAD.encode(bytes))
}

fn entry_precedes_cursor(entry: &QuarantineEntry, cursor: &CursorPosition) -> bool {
    entry.detection_date < cursor.detection_date
        || (entry.detection_date == cursor.detection_date && entry.id < cursor.id)
}

fn entry_from_row(row: &Row<'_>) -> rusqlite::Result<QuarantineEntry> {
    Ok(QuarantineEntry {
        id: row.get(0)?,
        original_path: RawPath(value_bytes(row, 1)?),
        quarantine_path: RawPath(value_bytes(row, 2)?),
        threat_name: crate::common::sanitize_line(&row.get::<_, String>(3)?),
        detection_date: row.get(4)?,
        file_size: row.get::<_, i64>(5)?.max(0) as u64,
        file_hash: row.get(6)?,
        original_permissions: (row.get::<_, Option<i64>>(7)?.unwrap_or(0o644) as u32) & 0o777,
        directory_id: row.get(8)?,
    })
}

fn directory_identity_at(path: &Path) -> io::Result<DirectoryIdentity> {
    let canonical = path.canonicalize()?;
    let directory = open_path(
        &canonical,
        libc::O_RDONLY | libc::O_DIRECTORY | libc::O_NOFOLLOW,
        0,
    )?;
    let metadata = directory.metadata()?;
    Ok(DirectoryIdentity {
        device: metadata.dev(),
        inode: metadata.ino(),
    })
}

fn read_directory_marker_at(path: &Path) -> io::Result<String> {
    let canonical = path.canonicalize()?;
    let marker = canonical.join(DIRECTORY_ID_MARKER);
    let mut file = open_path(
        &marker,
        libc::O_RDONLY | libc::O_NOFOLLOW | libc::O_NONBLOCK,
        0,
    )?;
    let metadata = file.metadata()?;
    if !metadata.is_file() {
        return Err(io::Error::other(
            "Quarantine directory marker is not a regular file",
        ));
    }
    let mut value = String::new();
    file.read_to_string(&mut value)?;
    Ok(value)
}

fn current_directory_id_at(path: &Path) -> Option<String> {
    let identity = directory_identity_at(path).ok()?;
    let value = read_directory_marker_at(path).ok()?;
    let (id, stored) = parse_directory_marker(&value)?;
    (stored == identity).then_some(id)
}

fn value_bytes(row: &Row<'_>, index: usize) -> rusqlite::Result<Vec<u8>> {
    match row.get_ref(index)? {
        ValueRef::Blob(value) | ValueRef::Text(value) => Ok(value.to_vec()),
        _ => Err(rusqlite::Error::FromSqlConversionFailure(
            index,
            rusqlite::types::Type::Blob,
            io::Error::other("quarantine path is neither BLOB nor TEXT").into(),
        )),
    }
}

fn open_path(path: &Path, flags: libc::c_int, mode: u32) -> io::Result<File> {
    let path = CString::new(path.as_os_str().as_bytes())
        .map_err(|_| io::Error::new(io::ErrorKind::InvalidInput, "path contains a NUL byte"))?;
    let fd = unsafe { libc::open(path.as_ptr(), flags, mode as libc::mode_t) };
    if fd < 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(unsafe { File::from_raw_fd(fd) })
}

fn fchmod(fd: libc::c_int, mode: u32) -> io::Result<()> {
    if unsafe { libc::fchmod(fd, mode as libc::mode_t) } == 0 {
        Ok(())
    } else {
        Err(io::Error::last_os_error())
    }
}

fn open_at(
    directory_fd: libc::c_int,
    name: &CStr,
    flags: libc::c_int,
    mode: u32,
) -> io::Result<File> {
    let fd = unsafe { libc::openat(directory_fd, name.as_ptr(), flags, mode as libc::mode_t) };
    if fd < 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(unsafe { File::from_raw_fd(fd) })
}

fn unlink_name(directory_fd: libc::c_int, name: &CStr) -> io::Result<()> {
    if unsafe { libc::unlinkat(directory_fd, name.as_ptr(), 0) } == 0 {
        Ok(())
    } else {
        Err(io::Error::last_os_error())
    }
}

struct PinnedParent {
    directory: File,
    name: CString,
}

fn pin_parent(path: &Path) -> io::Result<PinnedParent> {
    let parent = path
        .parent()
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "path has no parent"))?;
    let directory = open_path(
        parent,
        libc::O_RDONLY | libc::O_DIRECTORY | libc::O_NOFOLLOW,
        0,
    )?;
    let name = CString::new(
        path.file_name()
            .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "path has no file name"))?
            .as_bytes(),
    )
    .map_err(|_| io::Error::new(io::ErrorKind::InvalidInput, "path contains a NUL byte"))?;
    Ok(PinnedParent { directory, name })
}

fn ensure_name_identity(parent: &PinnedParent, pinned: &fs::Metadata) -> io::Result<()> {
    let mut stat = std::mem::MaybeUninit::<libc::stat>::uninit();
    if unsafe {
        libc::fstatat(
            parent.directory.as_raw_fd(),
            parent.name.as_ptr(),
            stat.as_mut_ptr(),
            libc::AT_SYMLINK_NOFOLLOW,
        )
    } != 0
    {
        return Err(io::Error::last_os_error());
    }
    let stat = unsafe { stat.assume_init() };
    if stat.st_dev == pinned.dev() as libc::dev_t && stat.st_ino == pinned.ino() as libc::ino_t {
        Ok(())
    } else {
        Err(io::Error::other(
            "File was replaced during operation; refusing to unlink it",
        ))
    }
}

fn open_destination_parent(destination: &Path) -> io::Result<(File, CString)> {
    if !destination.is_absolute() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "Restore destination must be absolute",
        ));
    }
    let mut directory = open_path(
        Path::new("/"),
        libc::O_RDONLY | libc::O_DIRECTORY | libc::O_NOFOLLOW,
        0,
    )?;
    let components = destination
        .components()
        .filter_map(|component| match component {
            Component::Normal(component) => Some(component),
            _ => None,
        })
        .collect::<Vec<_>>();
    let (leaf, parents) = components.split_last().ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "Restore destination has no file name",
        )
    })?;
    for part in parents {
        let part = CString::new(part.as_bytes())
            .map_err(|_| io::Error::new(io::ErrorKind::InvalidInput, "path contains a NUL byte"))?;
        let child = match open_at(
            directory.as_raw_fd(),
            &part,
            libc::O_RDONLY | libc::O_DIRECTORY | libc::O_NOFOLLOW,
            0,
        ) {
            Ok(child) => child,
            Err(error) if error.kind() == io::ErrorKind::NotFound => {
                if unsafe { libc::mkdirat(directory.as_raw_fd(), part.as_ptr(), 0o700) } != 0 {
                    return Err(io::Error::last_os_error());
                }
                let created = open_at(
                    directory.as_raw_fd(),
                    &part,
                    libc::O_RDONLY | libc::O_DIRECTORY | libc::O_NOFOLLOW,
                    0,
                )?;
                fchmod(created.as_raw_fd(), 0o700)?;
                // Sync the containing directory before descending, otherwise a
                // crash can lose the ancestor entry while the leaf was fsynced.
                directory.sync_all()?;
                created
            }
            Err(error) => return Err(error),
        };
        directory = child;
    }
    let leaf = CString::new(leaf.as_bytes())
        .map_err(|_| io::Error::new(io::ErrorKind::InvalidInput, "path contains a NUL byte"))?;
    Ok((directory, leaf))
}

fn copy_hash_fsync(source: &mut File, destination: &mut File, mode: u32) -> io::Result<String> {
    let mut hash = Sha256::new();
    let mut buffer = [0_u8; BUFFER_SIZE];
    loop {
        let read = source.read(&mut buffer)?;
        if read == 0 {
            break;
        }
        hash.update(&buffer[..read]);
        destination.write_all(&buffer[..read])?;
    }
    // Apply the restored mode before the durable flush so a crash cannot
    // leave the umask-created permission bits behind.
    fchmod(destination.as_raw_fd(), mode)?;
    destination.sync_all()?;
    Ok(hex::encode(hash.finalize()))
}

fn verify_hash(path: &Path, expected: &str) -> io::Result<()> {
    let mut file = open_path(path, libc::O_RDONLY | libc::O_NOFOLLOW, 0)?;
    if !file.metadata()?.is_file() {
        return Err(io::Error::other("Quarantined path is not a regular file"));
    }
    let actual = copy_hash(&mut file)?;
    if actual == expected {
        Ok(())
    } else {
        Err(io::Error::other(HashMismatch))
    }
}

fn copy_hash(file: &mut File) -> io::Result<String> {
    let mut hash = Sha256::new();
    let mut buffer = [0_u8; BUFFER_SIZE];
    loop {
        let read = file.read(&mut buffer)?;
        if read == 0 {
            break;
        }
        hash.update(&buffer[..read]);
    }
    Ok(hex::encode(hash.finalize()))
}

fn quarantine_name(source: &Path) -> Vec<u8> {
    let mut random = [0_u8; 8];
    if File::open("/dev/urandom")
        .and_then(|mut file| file.read_exact(&mut random))
        .is_err()
    {
        random = unix_timestamp().to_le_bytes();
    }
    let mut result = hex::encode(random).into_bytes();
    result.push(b'_');
    result.extend_from_slice(
        source
            .file_name()
            .unwrap_or_else(|| OsStr::new("payload"))
            .as_bytes(),
    );
    result
}

fn available_space(path: &Path) -> io::Result<u64> {
    let path = CString::new(path.as_os_str().as_bytes())
        .map_err(|_| io::Error::new(io::ErrorKind::InvalidInput, "path contains a NUL byte"))?;
    let mut stats = std::mem::MaybeUninit::<libc::statvfs>::zeroed();
    if unsafe { libc::statvfs(path.as_ptr(), stats.as_mut_ptr()) } != 0 {
        return Err(io::Error::last_os_error());
    }
    let stats = unsafe { stats.assume_init() };
    Ok(stats.f_bavail.saturating_mul(stats.f_frsize))
}

fn absolute_without_following(path: &Path) -> PathBuf {
    if path.is_absolute() {
        lexical_normalize(path)
    } else {
        lexical_normalize(
            &std::env::current_dir()
                .unwrap_or_else(|_| PathBuf::from("/"))
                .join(path),
        )
    }
}

fn lexical_normalize(path: &Path) -> PathBuf {
    let mut normalized = PathBuf::new();
    for component in path.components() {
        match component {
            Component::RootDir => normalized.push(Path::new("/")),
            Component::CurDir => {}
            Component::ParentDir => {
                normalized.pop();
            }
            Component::Normal(value) => normalized.push(value),
            Component::Prefix(_) => {}
        }
    }
    normalized
}

fn validate_restore_path(path: &Path) -> io::Result<()> {
    let bytes = path.as_os_str().as_bytes();
    if bytes.is_empty() || bytes.iter().any(|byte| matches!(byte, b'\n' | b'\r' | 0)) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "Invalid restore path",
        ));
    }
    let absolute = absolute_without_following(path);
    let protected = [
        "/etc", "/var", "/usr", "/bin", "/sbin", "/lib", "/lib64", "/boot", "/root", "/sys",
        "/proc",
    ];
    if protected.iter().any(|root| absolute.starts_with(root)) {
        return Err(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "Restore to protected system directory not allowed",
        ));
    }
    let mut current = PathBuf::from("/");
    for component in absolute.components() {
        if let Component::Normal(part) = component {
            current.push(part);
            if let Ok(metadata) = fs::symlink_metadata(&current) {
                if metadata.file_type().is_symlink() {
                    let target = current.canonicalize()?;
                    if protected.iter().any(|root| target.starts_with(root)) {
                        return Err(io::Error::new(
                            io::ErrorKind::PermissionDenied,
                            "Restore path contains symlink to protected directory",
                        ));
                    }
                }
            }
        }
    }
    Ok(())
}

fn sidecar_path(db_path: &Path, suffix: &[u8]) -> PathBuf {
    let mut raw = db_path.as_os_str().as_bytes().to_vec();
    raw.extend_from_slice(suffix);
    PathBuf::from(OsString::from_vec(raw))
}

/// Seconds since the epoch for a stored detection date.
///
/// The Rust backend writes RFC 3339 with an offset; the Python era wrote the
/// local clock without one. A local reading that the zone maps to a fold or a
/// gap cannot be placed with certainty, so it returns `None` and cleanup leaves
/// the entry alone rather than ageing it wrongly.
fn detection_epoch(value: &str) -> Option<i64> {
    let value = value.trim();
    if let Ok(timestamp) = value.parse::<jiff::Timestamp>() {
        return Some(timestamp.as_second());
    }
    let candidate = if value.len() == 10 {
        format!("{value}T00:00:00")
    } else {
        value.to_owned()
    };
    let civil = jiff::civil::DateTime::strptime("%Y-%m-%dT%H:%M:%S%.f", &candidate)
        .or_else(|_| jiff::civil::DateTime::strptime("%Y-%m-%dT%H:%M:%S", &candidate))
        .or_else(|_| jiff::civil::DateTime::strptime("%Y-%m-%d %H:%M:%S%.f", &candidate))
        .or_else(|_| jiff::civil::DateTime::strptime("%Y-%m-%d %H:%M:%S", &candidate))
        .ok()?;
    let zone = jiff::tz::TimeZone::system();
    let ambiguous = zone.to_ambiguous_timestamp(civil);
    if ambiguous.is_ambiguous() {
        return None;
    }
    ambiguous
        .compatible()
        .ok()
        .map(|timestamp| timestamp.as_second())
}

fn unix_timestamp() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs()
}

fn write_marker(path: &Path, timestamp: u64) -> io::Result<()> {
    let mut options = OpenOptions::new();
    options
        .write(true)
        .create(true)
        .truncate(true)
        .mode(DB_MODE)
        .custom_flags(libc::O_NOFOLLOW);
    let mut file = options.open(path)?;
    file.write_all(timestamp.to_string().as_bytes())?;
    file.sync_all()?;
    fchmod(file.as_raw_fd(), DB_MODE)
}

fn file_error(ctx: &Context, path: &Path, error: io::Error) -> OperationResult {
    OperationResult::failure(
        file_status(&error),
        interpolate(
            crate::i18n::translate(
                ctx,
                // Translators: Preserve `{path}` as a user-provided file path and `{error}` as the filesystem diagnostic.
                "Cannot quarantine {path}: {error}",
            ),
            &[
                ("path", path.display().to_string()),
                ("error", error.to_string()),
            ],
        ),
    )
}

fn restore_error_message(ctx: &Context, error: &io::Error) -> String {
    if error
        .get_ref()
        .is_some_and(|cause| cause.is::<HashMismatch>())
    {
        crate::i18n::translate(
            ctx,
            // Translators: The em dash separates the integrity failure from its consequence.
            "File hash mismatch — file may be corrupted",
        )
    } else {
        error.to_string()
    }
}

fn interpolate(message: String, values: &[(&str, String)]) -> String {
    values.iter().fold(message, |rendered, (key, value)| {
        rendered.replace(&format!("{{{key}}}"), value)
    })
}

fn file_status(error: &io::Error) -> Status {
    match error.raw_os_error() {
        Some(libc::ENOENT) => Status::FileNotFound,
        Some(libc::EACCES) | Some(libc::EPERM) => Status::PermissionDenied,
        Some(libc::ENOSPC) => Status::DiskFull,
        _ => Status::Error,
    }
}

fn restore_error_status(error: &io::Error) -> Status {
    match error.raw_os_error() {
        Some(libc::EEXIST) => Status::RestoreDestinationExists,
        Some(libc::ELOOP) => Status::InvalidRestorePath,
        _ if matches!(
            error.kind(),
            io::ErrorKind::InvalidInput | io::ErrorKind::PermissionDenied
        ) && error.to_string().to_ascii_lowercase().contains("restore") =>
        {
            Status::InvalidRestorePath
        }
        _ => file_status(error),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::os::unix::fs::{symlink, PermissionsExt};

    #[test]
    fn legacy_quarantine_directory_is_mapped_into_the_migrated_tree() {
        use crate::common::{Context, Paths};
        let root = tempfile::tempdir().unwrap();
        let home = root.path().join("home");
        let data_home = root.path().join("data");
        let config_dir = root.path().join("config/linux-defender");
        let data_dir = data_home.join("linux-defender");
        std::fs::create_dir_all(&config_dir).unwrap();
        let legacy = data_home.join("clamui/quarantine/custom");
        std::fs::write(
            config_dir.join("settings.json"),
            serde_json::json!({ "quarantine_directory": legacy.to_string_lossy() }).to_string(),
        )
        .unwrap();
        let ctx = Context::with_paths(Paths {
            home,
            config_dir,
            data_dir: data_dir.clone(),
        })
        .unwrap();
        let manager = QuarantineManager::from_context(&ctx).unwrap();
        assert_eq!(manager.quarantine_dir, data_dir.join("quarantine/custom"));
    }

    #[test]
    fn quarantine_directory_must_stay_inside_the_data_directory() {
        let root = std::path::Path::new("/home/user/.local/share/linux-defender");
        assert!(is_within_directory(&root.join("quarantine"), root));
        assert!(!is_within_directory(root, root));
        assert!(!is_within_directory(std::path::Path::new("/etc"), root));
        assert!(!is_within_directory(
            &root.join("quarantine/../../etc"),
            root
        ));
    }

    #[test]
    fn pinned_payload_parent_cannot_be_redirected_before_unlink() {
        let root = tempfile::tempdir().unwrap();
        let mutable_ancestor = root.path().join("a/swap");
        let payload = mutable_ancestor.join("quarantine/payload");
        let victim_root = root.path().join("victim/quarantine");
        fs::create_dir_all(payload.parent().unwrap()).unwrap();
        fs::create_dir_all(&victim_root).unwrap();
        fs::write(&payload, b"quarantine payload").unwrap();
        let victim = victim_root.join("payload");
        fs::write(&victim, b"must not be deleted").unwrap();

        let parent = pin_parent(&payload).unwrap();
        let payload_file = open_at(
            parent.directory.as_raw_fd(),
            &parent.name,
            libc::O_RDONLY | libc::O_NOFOLLOW,
            0,
        )
        .unwrap();
        let metadata = payload_file.metadata().unwrap();
        let moved_ancestor = root.path().join("a/swap-original");
        fs::rename(&mutable_ancestor, &moved_ancestor).unwrap();
        symlink(root.path().join("victim"), &mutable_ancestor).unwrap();

        ensure_name_identity(&parent, &metadata).unwrap();
        unlink_name(parent.directory.as_raw_fd(), &parent.name).unwrap();
        assert!(!moved_ancestor.join("quarantine/payload").exists());
        assert_eq!(fs::read(victim).unwrap(), b"must not be deleted");
    }

    fn posix_locks_on_inode(locked_inode: u64) -> Vec<String> {
        let inode_text = locked_inode.to_string();
        fs::read_to_string("/proc/locks")
            .expect("the kernel lock table")
            .lines()
            .filter(|lock_line| {
                lock_line.contains("POSIX")
                    && lock_line
                        .split_whitespace()
                        .nth(5)
                        .and_then(|device_and_inode| device_and_inode.rsplit(':').next())
                        == Some(inode_text.as_str())
            })
            .map(str::to_owned)
            .collect()
    }

    fn wait_for_posix_lock(locked_inode: u64) -> Vec<String> {
        // The kernel updates `/proc/locks` synchronously, but under the
        // parallel test suite the proc read can transiently race a lock-table
        // transition. Poll briefly so the regression assertion is about the
        // lock actually surviving, not a single unlucky snapshot.
        for _ in 0..50 {
            let locks = posix_locks_on_inode(locked_inode);
            if !locks.is_empty() {
                return locks;
            }
            std::thread::sleep(Duration::from_millis(10));
        }
        Vec::new()
    }

    #[test]
    fn open_connections_keep_their_shared_memory_lock_and_private_database_modes() {
        let root = tempfile::tempdir().unwrap();
        let manager = QuarantineManager {
            db_path: root.path().join("quarantine.db"),
            quarantine_dir: root.path().join("quarantine"),
        };
        let state = QuarantineDatabaseState::default();
        manager.initialize_database(&state).unwrap();
        let first = manager.connection().unwrap();
        first
            .execute_batch(
                "CREATE TABLE lock_probe (probe_value INTEGER);\n\
                 BEGIN IMMEDIATE;\n\
                 INSERT INTO lock_probe VALUES (1);",
            )
            .unwrap();
        let second = manager.connection().unwrap();
        for path in [
            manager.db_path.clone(),
            sidecar_path(&manager.db_path, b"-wal"),
            sidecar_path(&manager.db_path, b"-shm"),
        ] {
            assert_eq!(
                fs::metadata(&path).unwrap().mode() & 0o777,
                DB_MODE,
                "{} must stay private",
                path.display()
            );
        }
        let shared_memory_inode = fs::metadata(sidecar_path(&manager.db_path, b"-shm"))
            .unwrap()
            .ino();
        // `first` holds an explicit write transaction, so SQLite must keep a
        // live POSIX lock on `-shm` until COMMIT. Opening `second` must not
        // reopen and close that sidecar behind SQLite's back.
        assert!(
            !wait_for_posix_lock(shared_memory_inode).is_empty(),
            "opening another connection dropped the live shared-memory lock"
        );
        first.execute_batch("COMMIT;").unwrap();
        assert_eq!(
            first
                .query_row("SELECT probe_value FROM lock_probe;", [], |row| {
                    row.get::<_, i64>(0)
                })
                .unwrap(),
            1
        );
        drop(second);
        drop(first);
    }

    #[test]
    fn sidecar_permissions_are_tightened_and_symlinks_are_refused_before_open() {
        let root = tempfile::tempdir().unwrap();
        let manager = QuarantineManager {
            db_path: root.path().join("quarantine.db"),
            quarantine_dir: root.path().join("quarantine"),
        };
        let state = QuarantineDatabaseState::default();
        manager.initialize_database(&state).unwrap();
        let wal = sidecar_path(&manager.db_path, b"-wal");
        fs::write(&wal, b"old wal").unwrap();
        fs::set_permissions(&wal, fs::Permissions::from_mode(0o644)).unwrap();
        manager.secure_database_files().unwrap();
        assert_eq!(fs::metadata(&wal).unwrap().mode() & 0o777, DB_MODE);

        let victim = root.path().join("victim");
        fs::write(&victim, b"untouched").unwrap();
        let shm = sidecar_path(&manager.db_path, b"-shm");
        fs::remove_file(&shm).ok();
        symlink(&victim, &shm).unwrap();
        let error = manager.secure_database_files().unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::PermissionDenied);
        assert_eq!(fs::read(&victim).unwrap(), b"untouched");
    }

    #[test]
    fn detection_epoch_reads_both_stored_shapes_and_rejects_junk() {
        let rfc3339 = "2026-12-15T10:00:00Z";
        assert_eq!(
            detection_epoch(rfc3339),
            Some(rfc3339.parse::<jiff::Timestamp>().unwrap().as_second())
        );
        assert!(detection_epoch("2026-12-15 10:00:00").is_some());
        assert!(detection_epoch("2026-12-15T10:00:00").is_some());
        assert_eq!(
            detection_epoch("2026-12-15"),
            detection_epoch("2026-12-15T00:00:00")
        );
        assert_eq!(detection_epoch("not a date"), None);
    }
}
