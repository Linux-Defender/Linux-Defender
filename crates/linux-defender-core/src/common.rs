use crate::{settings, AppResult};
use serde::Serialize;
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::{
    any::{Any, TypeId},
    collections::HashMap,
    env,
    ffi::{CStr, CString, OsStr, OsString},
    fs::{self, File, OpenOptions},
    io::{self, Write},
    os::{
        fd::{AsRawFd, FromRawFd},
        unix::{
            ffi::{OsStrExt, OsStringExt},
            fs::{OpenOptionsExt, PermissionsExt},
        },
    },
    path::{Component, Path, PathBuf},
    process::Command,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
};
use uuid::Uuid;

/// Lowercase SHA-256 of a UTF-8 string, shared by URL scan identity paths.
pub fn sha256_hex(input: &str) -> String {
    hex::encode(Sha256::digest(input.as_bytes()))
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Paths {
    pub home: PathBuf,
    pub config_dir: PathBuf,
    pub data_dir: PathBuf,
}

impl Paths {
    pub fn from_environment() -> AppResult<Self> {
        let home = env::var_os("HOME")
            .filter(|path| !path.is_empty())
            .map(PathBuf::from)
            .ok_or_else(|| "HOME is not set".to_owned())?;
        let config_home = env::var_os("XDG_CONFIG_HOME")
            .filter(|path| !path.is_empty())
            .map(PathBuf::from)
            .unwrap_or_else(|| home.join(".config"));
        let data_home = env::var_os("XDG_DATA_HOME")
            .filter(|path| !path.is_empty())
            .map(PathBuf::from)
            .unwrap_or_else(|| home.join(".local/share"));

        Self {
            home: home.clone(),
            config_dir: config_home.join("linux-defender"),
            data_dir: data_home.join("linux-defender"),
        }
        .migrate_legacy_data(&config_home, &data_home)
    }

    fn migrate_legacy_data(self, config_home: &Path, data_home: &Path) -> AppResult<Self> {
        // Use the XDG-relative legacy locations on every platform. Under
        // Flatpak, HOME/XDG_*_HOME are remapped into this app's sandbox, so a
        // publisher-side `flatpak build-commit-from --end-of-life-rebase`
        // places migrated data at `data_home/clamui`; the old app's
        // `~/.var/app/<old-id>` tree is never visible inside the sandbox.
        let legacy_config = config_home.join("clamui");
        let legacy_data = data_home.join("clamui");

        migrate_legacy_directory(&legacy_config, &self.config_dir)?;
        migrate_legacy_directory(&legacy_data, &self.data_dir)?;
        Ok(self)
    }
}

/// Moves an existing per-user data directory into the current location. If
/// both trees contain data, the legacy files are merged into the current tree
/// (without deleting them) and the old directory is renamed `<name>.migrated`.
fn migrate_legacy_directory(legacy: &Path, current: &Path) -> AppResult<()> {
    let legacy_metadata = match fs::symlink_metadata(legacy) {
        Ok(metadata) => metadata,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(()),
        Err(error) => return Err(format!("Could not inspect legacy data directory: {error}")),
    };
    if !legacy_metadata.is_dir() {
        return Err(format!(
            "Legacy data path {} is not a regular directory; move it aside before starting Linux Defender",
            legacy.display()
        ));
    }

    let current_metadata = match fs::symlink_metadata(current) {
        Ok(metadata) => Some(metadata),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => None,
        Err(error) => {
            return Err(format!(
                "Could not inspect Linux Defender data directory: {error}"
            ))
        }
    };
    if let Some(metadata) = current_metadata {
        if !metadata.is_dir() {
            return Err(format!(
                "Linux Defender data path {} is not a regular directory",
                current.display()
            ));
        }
        let mut entries = fs::read_dir(current)
            .map_err(|error| format!("Could not inspect Linux Defender data directory: {error}"))?;
        if entries.next().is_some() {
            return merge_legacy_directory_into_current(legacy, current);
        }
        fs::remove_dir(current)
            .map_err(|error| format!("Could not prepare Linux Defender data migration: {error}"))?;
    }

    let parent = current
        .parent()
        .ok_or_else(|| "Linux Defender data directory has no parent".to_owned())?;
    fs::create_dir_all(parent)
        .map_err(|error| format!("Could not create Linux Defender data directory: {error}"))?;
    fs::rename(legacy, current).map_err(|error| {
        format!(
            "Could not migrate existing Linux Defender data from {} to {}: {error}. The original data remains in place",
            legacy.display(),
            current.display()
        )
    })?;
    log::info!("Migrated Linux Defender data from {}", legacy.display());
    Ok(())
}

/// When both the legacy and the current data directories contain entries,
/// merge the legacy tree into the current one — the current tree wins on
/// conflicts — and then move the legacy directory aside so the app can start
/// without manual merging.
fn merge_legacy_directory_into_current(legacy: &Path, current: &Path) -> AppResult<()> {
    merge_legacy_entries(legacy, current)?;
    let aside = unique_legacy_aside_path(legacy)?;
    if let Err(error) = fs::rename(legacy, &aside) {
        // The legacy data has already been copied into the current tree, so
        // leaving the original in place is safe: the merge is idempotent and
        // current entries always win. Housekeeping must never block startup.
        log::warn!(
            "Merged legacy data directory {} into {} but could not move it aside to {}: {error}",
            legacy.display(),
            current.display(),
            aside.display()
        );
        return Ok(());
    }
    log::info!(
        "Merged legacy data directory {} into {}; moved aside to {}",
        legacy.display(),
        current.display(),
        aside.display()
    );
    Ok(())
}

/// Copies legacy entries that the current tree does not already have. Current
/// entries win on conflicts; nothing in the current tree is overwritten.
fn merge_legacy_entries(legacy: &Path, current: &Path) -> AppResult<()> {
    for entry in fs::read_dir(legacy).map_err(|error| {
        format!(
            "Could not inspect legacy data directory {}: {error}",
            legacy.display()
        )
    })? {
        let entry = entry.map_err(|error| {
            format!(
                "Could not inspect legacy data directory {}: {error}",
                legacy.display()
            )
        })?;
        let source = entry.path();
        let relative = source
            .strip_prefix(legacy)
            .map_err(|error| format!("Unexpected path while merging legacy data: {error}"))?;
        let target = current.join(relative);
        let file_type = entry
            .file_type()
            .map_err(|error| format!("Could not inspect {}: {error}", source.display()))?;
        if file_type.is_symlink() {
            return Err(format!("Refusing to merge symlink {}", source.display()));
        }
        if file_type.is_dir() {
            match target.symlink_metadata() {
                Ok(metadata) if metadata.file_type().is_symlink() => {
                    return Err(format!(
                        "Refusing to merge into symlink {}",
                        target.display()
                    ));
                }
                // The current tree wins: a file at this path outranks a
                // legacy directory, so skip the legacy subtree entirely.
                Ok(metadata) if !metadata.is_dir() => continue,
                Ok(_) => {}
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                    fs::create_dir_all(&target).map_err(|error| {
                        format!("Could not prepare directory {}: {error}", target.display())
                    })?;
                }
                Err(error) => {
                    return Err(format!("Could not inspect {}: {error}", target.display()));
                }
            }
            merge_legacy_entries(&source, &target)?;
            continue;
        }
        if target.symlink_metadata().is_ok() {
            continue;
        }
        if let Some(parent) = target.parent() {
            fs::create_dir_all(parent).map_err(|error| {
                format!("Could not prepare directory {}: {error}", parent.display())
            })?;
        }
        fs::copy(&source, &target).map_err(|error| {
            format!(
                "Could not merge {} into {}: {error}",
                source.display(),
                target.display()
            )
        })?;
    }
    Ok(())
}

/// Returns the first free path to move the legacy directory to (`<name>.migrated`,
/// then `<name>.migrated-1`, `-2`, and so on). The search is deliberately
/// unbounded: every launch that finds a recreated legacy tree must be able to
/// move it aside, no matter how many earlier migrations already happened.
fn unique_legacy_aside_path(legacy: &Path) -> AppResult<PathBuf> {
    let name = legacy.file_name().and_then(|name| name.to_str());
    let Some(name) = name else {
        return Err(format!(
            "Legacy data directory {} has no name",
            legacy.display()
        ));
    };
    let mut candidate = legacy.with_file_name(format!("{name}.migrated"));
    for index in 0..u32::MAX {
        if index > 0 {
            candidate = legacy.with_file_name(format!("{name}.migrated-{index}"));
        }
        match fs::symlink_metadata(&candidate) {
            Ok(_) => continue,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(candidate),
            Err(error) => {
                return Err(format!(
                    "Could not inspect {}: {error}",
                    candidate.display()
                ));
            }
        }
    }
    // Practically unreachable; kept as a fail-closed guard.
    Err(format!(
        "Could not find a free aside path for legacy data directory {}",
        legacy.display()
    ))
}

#[derive(Clone, Debug, Serialize)]
pub struct Event {
    pub event: String,
    pub data: Value,
}

type EventSink = dyn Fn(Event) + Send + Sync + 'static;
type JobRegistry = Arc<Mutex<HashMap<String, Arc<AtomicBool>>>>;
type SharedStateRegistry = Arc<Mutex<HashMap<TypeId, Arc<dyn Any + Send + Sync>>>>;

#[derive(Clone)]
pub struct Context {
    pub paths: Paths,
    emitter: Arc<EventSink>,
    settings_lock: Arc<Mutex<()>>,
    jobs: JobRegistry,
    shared_state: SharedStateRegistry,
    interrupt_latch: Option<Arc<AtomicBool>>,
}

impl Context {
    pub fn new() -> AppResult<Self> {
        Self::with_paths(Paths::from_environment()?)
    }

    pub fn with_paths(paths: Paths) -> AppResult<Self> {
        if paths.home.as_os_str().is_empty()
            || paths.config_dir.as_os_str().is_empty()
            || paths.data_dir.as_os_str().is_empty()
        {
            return Err("Linux Defender paths must not be empty".to_owned());
        }
        Ok(Self {
            paths,
            emitter: Arc::new(|_| {}),
            settings_lock: Arc::new(Mutex::new(())),
            jobs: Arc::new(Mutex::new(HashMap::new())),
            shared_state: Arc::new(Mutex::new(HashMap::new())),
            interrupt_latch: None,
        })
    }

    pub fn with_emitter(self, emitter: impl Fn(Event) + Send + Sync + 'static) -> Self {
        Self {
            emitter: Arc::new(emitter),
            ..self
        }
    }

    /// Adds the CLI-owned interrupt latch to a headless context. GUI/native
    /// contexts keep the default `None` and are unaffected by process signals.
    pub fn with_interrupt_latch(self, interrupt_latch: Arc<AtomicBool>) -> Self {
        Self {
            interrupt_latch: Some(interrupt_latch),
            ..self
        }
    }

    pub fn interrupted(&self) -> bool {
        self.interrupt_latch
            .as_ref()
            .is_some_and(|latch| latch.load(Ordering::Acquire))
    }

    pub fn emit(&self, event: &str, data: Value) {
        (self.emitter)(Event {
            event: event.to_owned(),
            data,
        });
    }

    pub fn settings(&self) -> AppResult<Value> {
        let _guard = self
            .settings_lock
            .lock()
            .map_err(|_| "settings lock is poisoned".to_owned())?;
        settings::read(&self.paths)
    }

    pub fn update_settings(&self, patch: Value) -> AppResult<Value> {
        let _guard = self
            .settings_lock
            .lock()
            .map_err(|_| "settings lock is poisoned".to_owned())?;
        settings::update(&self.paths, patch)
    }

    /// Lazily stores one clone-shared, typed state value for this context.
    ///
    /// Domain modules use this for long-lived state such as per-context
    /// rate-limit counters without coupling `common` to a domain type.
    pub fn shared_state<T>(&self, create: impl FnOnce() -> T) -> AppResult<Arc<T>>
    where
        T: Send + Sync + 'static,
    {
        let mut registry = self
            .shared_state
            .lock()
            .map_err(|_| "shared state registry lock is poisoned".to_owned())?;
        let stored = registry
            .entry(TypeId::of::<T>())
            .or_insert_with(|| Arc::new(create()));
        Arc::downcast::<T>(Arc::clone(stored))
            .map_err(|_| "shared state registry type mismatch".to_owned())
    }

    pub fn job(&self, id: &str) -> AppResult<Job> {
        if id.is_empty() {
            return Err("operation id must not be empty".to_owned());
        }
        let mut jobs = self
            .jobs
            .lock()
            .map_err(|_| "operation registry lock is poisoned".to_owned())?;
        if jobs.contains_key(id) {
            return Err(format!("operation '{id}' is already running"));
        }

        // The signal worker stores the latch before taking this registry lock
        // for cancel_all. Reading it while the registration lock is held closes
        // the SIGINT-before-registration race without sharing flags between
        // unrelated jobs.
        let cancelled = Arc::new(AtomicBool::new(self.interrupted()));
        jobs.insert(id.to_owned(), Arc::clone(&cancelled));
        Ok(Job {
            id: id.to_owned(),
            cancelled,
            registry: Arc::clone(&self.jobs),
        })
    }

    pub fn cancel(&self, id: &str) -> bool {
        let Ok(jobs) = self.jobs.lock() else {
            return false;
        };
        let Some(cancelled) = jobs.get(id) else {
            return false;
        };
        cancelled.store(true, Ordering::Release);
        true
    }

    pub fn cancel_all(&self) {
        if let Ok(jobs) = self.jobs.lock() {
            for cancelled in jobs.values() {
                cancelled.store(true, Ordering::Release);
            }
        }
    }
}

pub struct Job {
    pub id: String,
    pub cancelled: Arc<AtomicBool>,
    registry: JobRegistry,
}

impl Drop for Job {
    fn drop(&mut self) {
        if let Ok(mut jobs) = self.registry.lock() {
            jobs.remove(&self.id);
        }
    }
}

fn open_directory_nofollow(path: &Path) -> io::Result<File> {
    let mut directory = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_DIRECTORY | libc::O_NOFOLLOW | libc::O_CLOEXEC)
        .open("/")?;
    for component in path.components() {
        match component {
            Component::RootDir | Component::CurDir => continue,
            Component::Normal(name) => {
                let name = CString::new(name.as_bytes()).map_err(|_| {
                    io::Error::new(io::ErrorKind::InvalidInput, "path contains NUL")
                })?;
                directory = open_at_directory(directory.as_raw_fd(), &name)?;
            }
            _ => {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidInput,
                    "path contains a non-normal component",
                ))
            }
        }
    }
    Ok(directory)
}

fn open_at_directory(parent_fd: libc::c_int, name: &CStr) -> io::Result<File> {
    let fd = unsafe {
        libc::openat(
            parent_fd,
            name.as_ptr(),
            libc::O_RDONLY | libc::O_DIRECTORY | libc::O_NOFOLLOW | libc::O_CLOEXEC,
            0,
        )
    };
    if fd < 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(unsafe { File::from_raw_fd(fd) })
}

fn open_or_create_child_directory(parent: &File, name: &CStr) -> io::Result<File> {
    match open_at_directory(parent.as_raw_fd(), name) {
        Ok(child) => Ok(child),
        Err(error) if error.kind() == io::ErrorKind::NotFound => {
            if unsafe { libc::mkdirat(parent.as_raw_fd(), name.as_ptr(), 0o777) } != 0 {
                let error = io::Error::last_os_error();
                if error.kind() != io::ErrorKind::AlreadyExists {
                    return Err(error);
                }
            }
            let child = open_at_directory(parent.as_raw_fd(), name)?;
            parent.sync_all()?;
            Ok(child)
        }
        Err(error) => Err(error),
    }
}

fn open_parent_directory(parent: &Path) -> AppResult<File> {
    let absolute = if parent.is_absolute() {
        parent.to_path_buf()
    } else {
        env::current_dir()
            .map_err(|error| format!("failed to resolve {}: {error}", parent.display()))?
            .join(parent)
    };
    let mut existing = absolute.clone();
    let mut missing = Vec::<OsString>::new();
    loop {
        match fs::symlink_metadata(&existing) {
            Ok(_) => break,
            Err(error) if error.kind() == io::ErrorKind::NotFound => {
                let Some(name) = existing.file_name() else {
                    return Err(format!(
                        "failed to create {}: no existing parent directory",
                        parent.display()
                    ));
                };
                missing.push(name.to_os_string());
                if !existing.pop() {
                    return Err(format!(
                        "failed to create {}: no existing parent directory",
                        parent.display()
                    ));
                }
            }
            Err(error) => return Err(format!("failed to create {}: {error}", parent.display())),
        }
    }
    let canonical = existing
        .canonicalize()
        .map_err(|error| format!("failed to create {}: {error}", parent.display()))?;
    let mut directory = open_directory_nofollow(&canonical)
        .map_err(|error| format!("failed to create {}: {error}", parent.display()))?;
    for name in missing.into_iter().rev() {
        let c_name = CString::new(name.as_bytes())
            .map_err(|_| format!("failed to create {}: path contains NUL", parent.display()))?;
        directory = open_or_create_child_directory(&directory, &c_name)
            .map_err(|error| format!("failed to create {}: {error}", parent.display()))?;
    }
    Ok(directory)
}

pub fn atomic_write(path: &Path, bytes: &[u8], mode: u32) -> AppResult<()> {
    let parent = match path
        .parent()
        .filter(|parent| !parent.as_os_str().is_empty())
    {
        Some(parent) => parent,
        None if path.file_name().is_some() => Path::new("."),
        None => return Err(format!("{} has no parent directory", path.display())),
    };
    let leaf = path
        .file_name()
        .ok_or_else(|| format!("{} has no file name", path.display()))?;
    let leaf_name = CString::new(leaf.as_bytes())
        .map_err(|_| format!("{} contains a NUL byte", path.display()))?;
    let parent_directory = open_parent_directory(parent)?;
    let parent_fd = parent_directory.as_raw_fd();
    let file_label = leaf.to_string_lossy();

    let mut temporary = None;
    for _ in 0..32 {
        let candidate = format!(".{file_label}.{}.tmp", Uuid::new_v4());
        let candidate = CString::new(candidate)
            .map_err(|_| "temporary file name contains a NUL byte".to_owned())?;
        let fd = unsafe {
            libc::openat(
                parent_fd,
                candidate.as_ptr(),
                libc::O_WRONLY | libc::O_CREAT | libc::O_EXCL | libc::O_CLOEXEC | libc::O_NOFOLLOW,
                mode as libc::mode_t,
            )
        };
        if fd >= 0 {
            temporary = Some((candidate, unsafe { File::from_raw_fd(fd) }));
            break;
        }
        let error = io::Error::last_os_error();
        if error.kind() == io::ErrorKind::AlreadyExists {
            continue;
        }
        return Err(format!("failed to create temporary settings file: {error}"));
    }

    let Some((temporary_name, mut file)) = temporary else {
        return Err("failed to allocate a temporary file".to_owned());
    };
    let mut renamed = false;
    let write_result = (|| -> AppResult<()> {
        file.set_permissions(fs::Permissions::from_mode(mode))
            .map_err(|error| format!("failed to restrict temporary file permissions: {error}"))?;
        file.write_all(bytes)
            .map_err(|error| format!("failed to write {}: {error}", path.display()))?;
        file.sync_all()
            .map_err(|error| format!("failed to sync {}: {error}", path.display()))?;
        let status = unsafe {
            libc::renameat(
                parent_fd,
                temporary_name.as_ptr(),
                parent_fd,
                leaf_name.as_ptr(),
            )
        };
        if status != 0 {
            return Err(format!(
                "failed to replace {}: {}",
                path.display(),
                io::Error::last_os_error()
            ));
        }
        renamed = true;
        parent_directory
            .sync_all()
            .map_err(|error| format!("failed to sync {}: {error}", parent.display()))?;
        Ok(())
    })();

    if write_result.is_err() && !renamed {
        let _ = unsafe { libc::unlinkat(parent_fd, temporary_name.as_ptr(), 0) };
    }
    write_result
}

/// Environment variable the AppImage launcher sets to the caller's working
/// directory. The bundled GTK launcher changes into the AppDir before it starts
/// the application, so a relative CLI path would otherwise resolve there.
pub const LAUNCH_CWD_ENV: &str = "LINUX_DEFENDER_LAUNCH_CWD";

/// Restores the working directory saved by the AppImage launcher and removes
/// the variable so child processes do not inherit it. Does nothing outside an
/// AppImage. Returns whether the working directory was changed.
///
/// Call this once at startup, before arguments are interpreted.
pub fn restore_launch_cwd() -> bool {
    let value = env::var_os(LAUNCH_CWD_ENV);
    // Remove it even when it is unusable, so no child process sees a stale entry.
    env::remove_var(LAUNCH_CWD_ENV);
    let Ok(executable) = env::current_exe() else {
        return false;
    };
    let appdir = env::var_os("APPDIR");
    launch_cwd_from(value.as_deref(), appdir.as_deref(), &executable)
        .is_some_and(|dir| env::set_current_dir(dir).is_ok())
}

/// The directory to restore, or `None` when this process did not start from a
/// launcher inside the AppDir.
///
/// The directory must be absolute, must still exist, and the running executable
/// must live in the AppDir: an unrelated program that inherited the variable
/// must not have its working directory moved.
pub fn launch_cwd_from(
    value: Option<&OsStr>,
    appdir: Option<&OsStr>,
    executable: &Path,
) -> Option<PathBuf> {
    let appdir = fs::canonicalize(appdir?).ok()?;
    if !fs::canonicalize(executable).ok()?.starts_with(&appdir) {
        return None;
    }
    let dir = PathBuf::from(value?);
    (dir.is_absolute() && dir.is_dir()).then_some(dir)
}

/// Returns the AppDir's `usr` directory for a running AppImage executable.
///
/// WebKitGTK in the AppImage resolves its helper processes through a relative
/// `././/lib/<triplet>/webkit2gtk-4.1` path, so the GUI process must keep its
/// working directory at `$APPDIR/usr`. Only an executable that lives inside
/// the AppDir qualifies; a stale `APPDIR` inherited from another process is
/// ignored.
pub fn appimage_gui_cwd(appdir: Option<&OsStr>, executable: &Path) -> Option<PathBuf> {
    let appdir = fs::canonicalize(appdir?).ok()?;
    let executable = fs::canonicalize(executable).ok()?;
    if !executable.starts_with(&appdir) {
        return None;
    }
    let usr = fs::canonicalize(executable.parent()?.parent()?).ok()?;
    (usr.starts_with(&appdir) && usr.join("lib").is_dir()).then_some(usr)
}

/// Moves an AppImage GUI process back into `$APPDIR/usr` after Tauri's
/// single-instance plugin has observed the caller's directory and platform
/// initialization starts the webview. The caller's directory is still used
/// first for relative CLI and GUI target arguments.
pub fn restore_appimage_gui_cwd() -> bool {
    let Ok(executable) = env::current_exe() else {
        return false;
    };
    let appdir = env::var_os("APPDIR");
    appimage_gui_cwd(appdir.as_deref(), &executable)
        .is_some_and(|dir| env::set_current_dir(dir).is_ok())
}

pub fn is_flatpak() -> bool {
    Path::new("/.flatpak-info").is_file()
}

/// Root of the running snap (`$SNAP`), when this executable was started from
/// it. The executable must live below `$SNAP`: other classic snaps such as
/// editors leak `SNAP*` variables into terminals that start unrelated builds.
pub fn snap_root() -> Option<PathBuf> {
    env::var_os("SNAP_NAME")?;
    let root = PathBuf::from(env::var_os("SNAP")?);
    let executable = env::current_exe().ok()?;
    (root.is_absolute() && executable.starts_with(&root)).then_some(root)
}

pub fn is_snap() -> bool {
    snap_root().is_some()
}

/// Variables the classic-snap launcher sets so the bundled GTK/WebKitGTK
/// runtime loads its modules from the snap. Host tools must not inherit them.
const SNAP_RUNTIME_VARIABLES: &[&str] = &[
    "GDK_PIXBUF_MODULEDIR",
    "GIO_MODULE_DIR",
    "LIBGL_DRIVERS_PATH",
    "__EGL_VENDOR_LIBRARY_DIRS",
    "GST_PLUGIN_SYSTEM_PATH",
    "GST_PLUGIN_SCANNER",
    "WEBKIT_DMABUF_RENDERER_FORCE_SHM",
];

/// Drop the entries below the snap root from a colon-separated search path.
pub fn without_snap_entries(search_path: &str, snap_root: &Path) -> String {
    search_path
        .split(':')
        .filter(|entry| !entry.is_empty() && !Path::new(entry).starts_with(snap_root))
        .collect::<Vec<_>>()
        .join(":")
}

pub fn host_command(program: &str, args: &[String]) -> Command {
    build_host_command(program, args, false)
}

/// Builds a host command whose arguments may contain non-UTF-8 paths, such as
/// quarantined payload names derived from arbitrary filenames.
pub fn host_command_os(program: &str, args: &[OsString]) -> Command {
    build_host_command(program, args, false)
}

pub(crate) fn watched_host_command(program: &str, args: &[String]) -> Command {
    build_host_command(program, args, true)
}

fn build_host_command<I, S>(program: &str, args: I, watch_bus: bool) -> Command
where
    I: IntoIterator<Item = S>,
    S: AsRef<OsStr>,
{
    let mut command = if is_flatpak() {
        let mut command = Command::new("flatpak-spawn");
        command.arg("--host");
        // The portal starts the host process from its own environment, so the
        // neutral locale has to be forwarded explicitly. LANGUAGE wins over
        // LC_ALL in gettext, so it must be cleared too.
        command.args(["--env=LC_ALL=C", "--env=LANGUAGE="]);
        if watch_bus {
            command.arg("--watch-bus");
        }
        command.arg(program).args(args);
        command
    } else {
        let mut command = Command::new(program);
        command.args(args);
        command
    };
    command.env("LC_ALL", "C").env_remove("LANGUAGE");
    for variable in [
        "LD_LIBRARY_PATH",
        "LD_PRELOAD",
        "PYTHONHOME",
        "PYTHONPATH",
        "PYTHONDONTWRITEBYTECODE",
        "GI_TYPELIB_PATH",
        "GTK_PATH",
        "GTK_EXE_PREFIX",
        "GTK_DATA_PREFIX",
        "GSETTINGS_SCHEMA_DIR",
        "GDK_PIXBUF_MODULE_FILE",
        "GDK_PIXBUF_MODULEDIR",
    ] {
        command.env_remove(variable);
    }
    if let Some(root) = snap_root() {
        for variable in SNAP_RUNTIME_VARIABLES {
            command.env_remove(variable);
        }
        if let Some(data_dirs) = env::var_os("XDG_DATA_DIRS") {
            let host_dirs = without_snap_entries(&data_dirs.to_string_lossy(), &root);
            if host_dirs.is_empty() {
                command.env_remove("XDG_DATA_DIRS");
            } else {
                command.env("XDG_DATA_DIRS", host_dirs);
            }
        }
    }
    for (key, _) in env::vars_os() {
        if key.to_string_lossy().starts_with("APPIMAGE")
            || key.to_string_lossy().starts_with("APPDIR")
        {
            command.env_remove(key);
        }
    }
    command
}

pub fn expand_path(path: &str) -> PathBuf {
    if path == "~" {
        return env::var_os("HOME")
            .map(PathBuf::from)
            .unwrap_or_else(|| PathBuf::from(path));
    }
    if let Some(rest) = path.strip_prefix("~/") {
        return env::var_os("HOME")
            .map(PathBuf::from)
            .map(|home| home.join(rest))
            .unwrap_or_else(|| PathBuf::from(path));
    }
    PathBuf::from(path)
}

/// Converts a local filesystem path to the JSON wire representation used by
/// native/frontend boundaries. UTF-8 paths remain unchanged; non-UTF-8 Unix
/// paths use a byte-preserving percent-encoded local file URI.
pub fn path_to_wire(path: &Path) -> String {
    let bytes = path.as_os_str().as_bytes();
    // A literal path beginning with "file:" must use the encoded form; always
    // escape the first byte so the wire cannot be mistaken for a plain path.
    let force_encoded = bytes.starts_with(b"file:");
    if !force_encoded {
        if let Ok(utf8) = std::str::from_utf8(bytes) {
            return utf8.to_owned();
        }
    }

    let mut wire = if bytes.starts_with(b"/") {
        String::from("file://")
    } else {
        String::from("file:")
    };
    for (index, &byte) in bytes.iter().enumerate() {
        if force_encoded && index == 0 {
            use std::fmt::Write as _;
            let _ = write!(wire, "%{byte:02X}");
            continue;
        }
        if matches!(
            byte,
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'/' | b'.' | b'-' | b'_' | b'~'
        ) {
            wire.push(byte as char);
        } else {
            use std::fmt::Write as _;
            let _ = write!(wire, "%{byte:02X}");
        }
    }
    wire
}

/// Decodes a plain UTF-8 path or the byte-preserving local `file:` wire
/// representation. It never expands `~`, resolves symlinks, or accepts an
/// authority-bearing URI.
pub fn path_from_wire(wire: &str) -> AppResult<PathBuf> {
    let encoded = if let Some(encoded) = wire.strip_prefix("file://") {
        if !encoded.starts_with('/') {
            return Err("file URI authority is not permitted".to_owned());
        }
        encoded
    } else if let Some(encoded) = wire.strip_prefix("file:") {
        encoded
    } else {
        return Ok(PathBuf::from(wire));
    };

    fn hex(value: u8) -> Option<u8> {
        match value {
            b'0'..=b'9' => Some(value - b'0'),
            b'a'..=b'f' => Some(value - b'a' + 10),
            b'A'..=b'F' => Some(value - b'A' + 10),
            _ => None,
        }
    }

    let source = encoded.as_bytes();
    let mut decoded = Vec::with_capacity(source.len());
    let mut index = 0;
    while index < source.len() {
        if source[index] == b'%' {
            if index + 2 >= source.len() {
                return Err("file URI contains an incomplete percent escape".to_owned());
            }
            let high = hex(source[index + 1])
                .ok_or_else(|| "file URI contains an invalid percent escape".to_owned())?;
            let low = hex(source[index + 2])
                .ok_or_else(|| "file URI contains an invalid percent escape".to_owned())?;
            decoded.push((high << 4) | low);
            index += 3;
        } else {
            decoded.push(source[index]);
            index += 1;
        }
    }
    if decoded.contains(&0) {
        return Err("file URI contains a NUL byte".to_owned());
    }
    Ok(PathBuf::from(std::ffi::OsString::from_vec(decoded)))
}

/// Strip ANSI/OSC escape sequences while leaving other control characters
/// (notably carriage returns used for in-place progress) untouched. Redaction
/// must run after this step so a key cannot be reassembled by stripping escapes.
pub fn strip_escape_sequences(input: &str) -> String {
    let chars: Vec<char> = input.chars().collect();
    let mut output = String::with_capacity(input.len());
    let mut index = 0;
    while index < chars.len() {
        if chars[index] != '\u{1b}' {
            output.push(chars[index]);
            index += 1;
            continue;
        }
        if index + 1 >= chars.len() {
            // A trailing ESC is incomplete; never leak it into output.
            index += 1;
            continue;
        }
        match chars[index + 1] {
            // CSI: parameter bytes 0x30-0x3F, intermediates 0x20-0x2F,
            // then exactly one final byte 0x40-0x7E. '~' is a valid final.
            '[' => {
                index += 2;
                while index < chars.len() {
                    let value = chars[index] as u32;
                    // An embedded ESC starts a new sequence (often an OSC
                    // title). Do not swallow it; let the outer loop hide it.
                    if value == 0x1b || !(0x20..=0x7e).contains(&value) {
                        break;
                    }
                    index += 1;
                    if (0x40..=0x7e).contains(&value) {
                        break;
                    }
                }
            }
            // OSC: consume through BEL or ST (ESC \), never leak the title.
            ']' => {
                index += 2;
                while index < chars.len() {
                    if chars[index] == '\u{7}' {
                        index += 1;
                        break;
                    }
                    if chars[index] == '\u{1b}'
                        && index + 1 < chars.len()
                        && chars[index + 1] == '\\'
                    {
                        index += 2;
                        break;
                    }
                    index += 1;
                }
            }
            _ => index += 2,
        }
    }
    output
}

fn is_bidi_override(character: char) -> bool {
    matches!(character, '\u{061c}' | '\u{200e}' | '\u{200f}' | '\u{202a}'..='\u{202e}' | '\u{2066}'..='\u{2069}')
}

pub fn sanitize_line(input: &str) -> String {
    strip_escape_sequences(input)
        .chars()
        .filter_map(|character| {
            let value = character as u32;
            if is_bidi_override(character)
                || (0xD800..=0xDFFF).contains(&value)
                || value == 0x7f
                || (0x80..=0x9f).contains(&value)
            {
                None
            } else if character == '\n'
                || character == '\r'
                || matches!(character, '\u{0085}' | '\u{2028}' | '\u{2029}')
            {
                Some(' ')
            } else if character == '\t' || value >= 0x20 {
                Some(character)
            } else {
                None
            }
        })
        .collect()
}

pub fn sanitize_text(input: &str) -> String {
    strip_escape_sequences(input)
        .chars()
        .filter(|character| {
            let value = *character as u32;
            !is_bidi_override(*character)
                && !(0xD800..=0xDFFF).contains(&value)
                && value != 0x7f
                && !(0x80..=0x9f).contains(&value)
                && (*character == '\n' || *character == '\r' || *character == '\t' || value >= 0x20)
        })
        .collect()
}

pub fn now_iso() -> String {
    // Same shape chrono produced: fixed millisecond precision with a Z suffix.
    jiff::Timestamp::now()
        .round(jiff::Unit::Millisecond)
        .expect("rounding a current timestamp to milliseconds cannot fail")
        .to_string()
}

/// Parse an RFC 3339 timestamp while keeping the offset it was written with.
///
/// Diagnostic timestamps describe the instant their source reported, so they
/// are never converted to the local zone; the offset is carried through to the
/// formatted output.
pub fn parse_rfc3339_with_offset(value: &str) -> Option<jiff::ZonedDateTime> {
    let timestamp: jiff::Timestamp = value.parse().ok()?;
    let offset = rfc3339_offset_seconds(value)?;
    let offset = jiff::tz::Offset::from_seconds(offset).ok()?;
    Some(timestamp.to_zoned_datetime(jiff::tz::TimeZone::fixed(offset)))
}

/// The time zone this machine is configured for.
///
/// Falls back to UTC only when the system zone cannot be read, so a listing is
/// never shown in an arbitrary zone.
pub fn local_time_zone() -> jiff::tz::TimeZone {
    jiff::tz::TimeZone::system()
}

/// Renders a stored timestamp in this machine's zone.
///
/// A record keeps the offset it was written with, but a list of records is read
/// by a person in one place: showing each entry in its own offset made a
/// history look out of order whenever the zone changed or a record came from a
/// different machine.
pub fn local_timestamp(timestamp: &str, format: &str) -> Option<String> {
    let parsed: jiff::Timestamp = timestamp.parse().ok()?;
    Some(
        parsed
            .to_zoned_datetime(local_time_zone())
            .strftime(format)
            .to_string(),
    )
}

/// The offset a bare `+HHMM`/`+HH:MM`/`Z` suffix was written with.
pub fn parse_offset_suffix(value: &str) -> Option<jiff::tz::Offset> {
    let value = value.trim();
    let seconds = if value.eq_ignore_ascii_case("Z") {
        0
    } else {
        let sign = match value.as_bytes().first()? {
            b'+' => 1,
            b'-' => -1,
            _ => return None,
        };
        let digits: String = value[1..].chars().filter(|c| *c != ':').collect();
        if digits.len() != 4 || !digits.chars().all(|c| c.is_ascii_digit()) {
            return None;
        }
        let hours: i32 = digits[..2].parse().ok()?;
        let minutes: i32 = digits[2..].parse().ok()?;
        if hours > 23 || minutes > 59 {
            return None;
        }
        sign * (hours * 3600 + minutes * 60)
    };
    jiff::tz::Offset::from_seconds(seconds).ok()
}

/// The offset an RFC 3339 string was written with, in seconds east of UTC.
///
/// `Z` and `+00:00` both mean UTC. A string without an offset is rejected
/// rather than assumed, so a malformed timestamp is never silently rezoned.
fn rfc3339_offset_seconds(value: &str) -> Option<i32> {
    let rest = value.get(10..)?;
    let rest = rest.strip_prefix(['T', 't', ' '])?;
    // Skip the time, which is HH:MM:SS[.fraction].
    let after_time = rest.find(['Z', 'z', '+', '-'])?;
    let offset = &rest[after_time..];
    if offset.starts_with(['Z', 'z']) {
        return Some(0);
    }
    let sign = if offset.starts_with('-') { -1 } else { 1 };
    let (hours, minutes) = offset.get(1..)?.split_once(':')?;
    let hours: i32 = hours.parse().ok()?;
    let minutes: i32 = minutes.parse().ok()?;
    if !(0..=23).contains(&hours) || !(0..=59).contains(&minutes) {
        return None;
    }
    Some(sign * (hours * 3600 + minutes * 60))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_listed_timestamp_is_shown_in_this_machine_s_zone() {
        // A record keeps the offset it was written with, but a history is read
        // in one place: two records an hour apart must not appear out of order
        // because they were written in different zones.
        let utc = "2026-12-14T10:00:00Z";
        // The same instant, written with a different offset.
        let plus_two = "2026-12-14T12:00:00+02:00";
        let rendered_utc = local_timestamp(utc, "%Y-%m-%d %H:%M").expect("utc record");
        let rendered_offset = local_timestamp(plus_two, "%Y-%m-%d %H:%M").expect("offset record");
        // Both describe the same instant, so both must render identically.
        assert_eq!(rendered_utc, rendered_offset);
        // And the same instant rendered in any zone is one string, not two.
        assert_eq!(local_timestamp(utc, "%Y"), Some("2026".to_owned()));
        assert_eq!(local_timestamp("not a timestamp", "%Y"), None);
    }

    #[test]
    fn a_relative_launch_directory_is_never_restored() {
        // A stale or hostile value must not move the process somewhere the
        // caller did not actually run from.
        let root = tempfile::tempdir().unwrap();
        let appdir = root.path().join("AppDir");
        let bin = appdir.join("usr/bin");
        fs::create_dir_all(&bin).unwrap();
        let executable = bin.join("linux-defender");
        fs::write(&executable, "").unwrap();
        let caller = root.path().join("caller");
        fs::create_dir(&caller).unwrap();

        assert_eq!(
            launch_cwd_from(
                Some(OsStr::new("relative/dir")),
                Some(appdir.as_os_str()),
                &executable
            ),
            None
        );
        assert_eq!(
            launch_cwd_from(Some(caller.as_os_str()), None, &executable),
            None
        );
        assert_eq!(
            launch_cwd_from(
                Some(OsStr::new("/nonexistent-launch-cwd")),
                Some(appdir.as_os_str()),
                &executable
            ),
            None,
            "a directory that no longer exists must not be restored"
        );
        assert_eq!(
            launch_cwd_from(
                Some(caller.as_os_str()),
                Some(appdir.as_os_str()),
                &executable
            ),
            Some(caller),
            "an absolute directory inside a real AppImage run is restored"
        );
    }

    #[test]
    fn an_unrelated_program_is_not_moved_into_the_appdir() {
        // Anything started from the AppImage inherits the variable; only the
        // executable that actually lives in the AppDir may use it.
        let root = tempfile::tempdir().unwrap();
        let appdir = root.path().join("AppDir");
        let bin = appdir.join("usr/bin");
        fs::create_dir_all(&bin).unwrap();
        let caller = root.path().join("caller");
        fs::create_dir(&caller).unwrap();
        let outsider = root.path().join("bin/other");
        fs::create_dir_all(outsider.parent().unwrap()).unwrap();
        fs::write(&outsider, "").unwrap();

        assert_eq!(
            launch_cwd_from(
                Some(caller.as_os_str()),
                Some(appdir.as_os_str()),
                &outsider
            ),
            None
        );
    }

    #[test]
    fn appimage_gui_returns_to_the_bundled_usr_directory() {
        // WebKitGTK's AppImage helper path is relative to $APPDIR/usr. Only
        // the bundled executable may use the inherited APPDIR to get there.
        let root = tempfile::tempdir().unwrap();
        let appdir = root.path().join("AppDir");
        let usr = appdir.join("usr");
        let bin = usr.join("bin");
        let lib = usr.join("lib");
        fs::create_dir_all(&bin).unwrap();
        fs::create_dir_all(&lib).unwrap();
        let bundled = bin.join("linux-defender");
        fs::write(&bundled, "").unwrap();
        let outsider = root.path().join("bin/other");
        fs::create_dir_all(outsider.parent().unwrap()).unwrap();
        fs::write(&outsider, "").unwrap();

        assert_eq!(
            appimage_gui_cwd(Some(appdir.as_os_str()), &bundled),
            Some(fs::canonicalize(&usr).unwrap())
        );
        assert_eq!(
            appimage_gui_cwd(Some(appdir.as_os_str()), &outsider),
            None,
            "an unrelated executable inheriting APPDIR must stay put"
        );
        assert_eq!(appimage_gui_cwd(None, &bundled), None);
    }

    #[test]
    fn rfc3339_offsets_survive_parsing() {
        // The offset a source reported must reach the formatted output
        // unchanged; converting to UTC would misreport the instant's zone.
        for (input, expected) in [
            ("2026-10-20T13:04:00+02:00", "2026-10-20 13:04 +02:00"),
            ("2026-10-20T13:04:00Z", "2026-10-20 13:04 +00:00"),
            ("2026-10-20T13:04:00.123-05:30", "2026-10-20 13:04 -05:30"),
        ] {
            let parsed = parse_rfc3339_with_offset(input).expect(input);
            assert_eq!(
                parsed.strftime("%Y-%m-%d %H:%M %:z").to_string(),
                expected,
                "{input}"
            );
        }
        assert!(parse_rfc3339_with_offset("not a timestamp").is_none());
        assert!(
            parse_rfc3339_with_offset("2026-10-20T13:04:00").is_none(),
            "a missing offset is rejected"
        );
    }

    #[test]
    fn offset_suffixes_parse_only_when_complete() {
        for (input, seconds) in [
            ("+0200", 7200),
            ("+02:00", 7200),
            ("-0530", -19800),
            ("Z", 0),
            ("z", 0),
        ] {
            let offset = parse_offset_suffix(input).expect(input);
            let rendered = jiff::civil::DateTime::default()
                .to_zoned_datetime(jiff::tz::TimeZone::fixed(offset))
                .expect("offset applies to the civil epoch")
                .strftime("%:z")
                .to_string();
            assert_eq!(rendered, expected_offset_text(seconds), "{input}");
        }
        for input in ["", "+2", "+020", "+a0b0", "+2400", "+0060", "0200"] {
            assert!(parse_offset_suffix(input).is_none(), "{input} accepted");
        }
    }

    fn expected_offset_text(seconds: i32) -> String {
        let sign = if seconds < 0 { '-' } else { '+' };
        let seconds = seconds.abs();
        format!("{sign}{:02}:{:02}", seconds / 3600, (seconds % 3600) / 60)
    }
    use std::sync::atomic::Ordering;

    #[test]
    fn host_commands_sanitize_environment_and_force_c_locale() {
        // Upstream #393: run in a child so the injected bundled-runtime
        // variables cannot affect parallel tests, and verify the FULL set that
        // host_command strips rather than relying on an unset parent env.
        const CHILD: &str = "LD_HOST_COMMAND_ENV_TEST";
        let variables = [
            ("LD_LIBRARY_PATH", "/bundled/lib"),
            ("LD_PRELOAD", ""),
            ("PYTHONHOME", "/bundled/python"),
            ("PYTHONPATH", "/bundled/python/lib"),
            ("PYTHONDONTWRITEBYTECODE", "1"),
            ("GI_TYPELIB_PATH", "/bundled/typelib"),
            ("GTK_PATH", "/bundled/gtk"),
            ("GTK_EXE_PREFIX", "/bundled"),
            ("GTK_DATA_PREFIX", "/bundled/share"),
            ("GSETTINGS_SCHEMA_DIR", "/bundled/schemas"),
            ("GDK_PIXBUF_MODULE_FILE", "/bundled/loaders.cache"),
            ("GDK_PIXBUF_MODULEDIR", "/bundled/loaders"),
            ("APPIMAGE", "/tmp/LinuxDefender.AppImage"),
            ("APPDIR", "/bundled"),
            // gettext checks LANGUAGE before LC_ALL; both must be neutral.
            ("LANGUAGE", "de:fr"),
        ];
        if env::var_os(CHILD).is_none() {
            let status = Command::new(env::current_exe().expect("current test binary"))
                .args([
                    "--exact",
                    "common::tests::host_commands_sanitize_environment_and_force_c_locale",
                ])
                .env(CHILD, "1")
                .env("LC_ALL", "POSIX")
                .envs(variables)
                .status()
                .expect("run isolated host-command test");
            assert!(status.success());
            return;
        }

        let command = host_command("clamscan", &["--version".to_owned()]);
        let envs: HashMap<_, _> = command.get_envs().collect();
        assert_eq!(
            envs.get(std::ffi::OsStr::new("LC_ALL")),
            Some(&Some(std::ffi::OsStr::new("C")))
        );
        for (variable, _) in variables {
            assert_eq!(
                envs.get(std::ffi::OsStr::new(variable)),
                Some(&None),
                "host command still passes {variable}"
            );
        }
    }

    #[test]
    fn legacy_directory_yields_to_a_current_file() {
        let temporary = tempfile::tempdir().expect("temp dir");
        let legacy = temporary.path().join("clamui");
        let current = temporary.path().join("linux-defender");
        fs::create_dir_all(legacy.join("nested")).expect("legacy dir");
        fs::write(legacy.join("nested/payload"), b"old").expect("legacy payload");
        fs::create_dir_all(&current).expect("current dir");
        fs::write(current.join("nested"), b"new").expect("current file");
        migrate_legacy_directory(&legacy, &current).expect("migration succeeds");
        assert_eq!(
            fs::read(current.join("nested")).expect("current wins"),
            b"new"
        );
        assert!(temporary
            .path()
            .join("clamui.migrated/nested/payload")
            .is_file());
    }

    #[test]
    fn legacy_merge_refuses_symlinks_on_both_sides() {
        let temporary = tempfile::tempdir().expect("temp dir");
        let legacy = temporary.path().join("clamui");
        let current = temporary.path().join("linux-defender");
        let outside = temporary.path().join("outside");
        fs::create_dir_all(legacy.join("nested")).expect("legacy dir");
        fs::create_dir_all(&current).expect("current dir");
        fs::create_dir_all(&outside).expect("outside dir");
        std::os::unix::fs::symlink(&outside, legacy.join("nested/link")).expect("legacy symlink");
        assert!(merge_legacy_entries(&legacy, &current).is_err());
        assert!(fs::read_dir(&outside).expect("outside").next().is_none());

        fs::remove_file(legacy.join("nested/link")).expect("remove legacy symlink");
        fs::remove_dir_all(current.join("nested")).expect("remove created directory");
        std::os::unix::fs::symlink(&outside, current.join("nested")).expect("current symlink");
        fs::write(legacy.join("nested/payload"), b"x").expect("legacy payload");
        assert!(merge_legacy_entries(&legacy, &current).is_err());
        assert!(fs::read_dir(&outside).expect("outside").next().is_none());
    }

    #[test]
    fn csi_sequence_cannot_swallow_an_embedded_osc_title() {
        let cleaned = strip_escape_sequences("\x1b[1\x1b]0;HIDDEN\x07X");
        assert!(!cleaned.contains("HIDDEN"), "OSC title leaked: {cleaned:?}");
    }

    #[test]
    fn literal_file_prefixed_path_round_trips() {
        for raw in [
            "file:notes.txt",
            "file:/tmp/report.txt",
            "file:notes%20.txt",
        ] {
            let path = Path::new(raw);
            let wire = path_to_wire(path);
            assert_eq!(path_from_wire(&wire).expect("decoded"), path);
        }
    }

    #[test]
    fn escape_stripping_consumes_csi_and_osc_sequences_exactly() {
        assert_eq!(
            strip_escape_sequences("\x1b]0;evil-title\x07hello"),
            "hello"
        );
        assert_eq!(strip_escape_sequences("\x1b[1~hello"), "hello");
        assert_eq!(
            strip_escape_sequences("progress\rline\x1b[2Kdone"),
            "progress\rlinedone"
        );
    }

    #[test]
    fn flatpak_style_xdg_legacy_directories_are_migrated() {
        // Flatpak remaps XDG_*_HOME into the app sandbox. A publisher-side
        // end-of-life rebase lands the old app's data at data_home/clamui.
        let temporary = tempfile::tempdir().expect("temp dir");
        let sandbox = temporary
            .path()
            .join(".var/app/io.github.linux_defender.linux-defender");
        let config_home = sandbox.join("config");
        let data_home = sandbox.join("data");
        fs::create_dir_all(config_home.join("clamui")).expect("config");
        fs::create_dir_all(data_home.join("clamui")).expect("legacy data");
        fs::write(
            data_home.join("clamui/settings.json"),
            b"{\"retained\":true}",
        )
        .expect("legacy settings");
        let paths = Paths {
            home: sandbox,
            config_dir: config_home.join("linux-defender"),
            data_dir: data_home.join("linux-defender"),
        }
        .migrate_legacy_data(&config_home, &data_home)
        .expect("migration");
        assert_eq!(paths.data_dir, data_home.join("linux-defender"));
        assert!(data_home.join("linux-defender/settings.json").exists());
        assert!(!data_home.join("clamui").exists());
    }

    #[test]
    fn legacy_data_directory_is_moved_without_changing_contents() {
        let temporary = tempfile::tempdir().expect("temp dir");
        let legacy = temporary.path().join("clamui");
        let current = temporary.path().join("linux-defender");
        fs::create_dir(&legacy).expect("legacy dir");
        fs::write(legacy.join("settings.json"), b"{\"retained\":true}").expect("legacy settings");

        migrate_legacy_directory(&legacy, &current).expect("migration");

        assert!(!legacy.exists());
        assert_eq!(
            fs::read(current.join("settings.json")).expect("migrated settings"),
            b"{\"retained\":true}"
        );
    }

    #[test]
    fn legacy_data_collision_merges_current_wins_and_moves_legacy_aside() {
        let temporary = tempfile::tempdir().expect("temp dir");
        let legacy = temporary.path().join("clamui");
        let current = temporary.path().join("linux-defender");
        fs::create_dir(&legacy).expect("legacy dir");
        fs::create_dir(&current).expect("current dir");
        fs::write(legacy.join("settings.json"), b"old").expect("legacy settings");
        fs::write(current.join("settings.json"), b"new").expect("current settings");
        fs::write(legacy.join("extra.json"), b"extra").expect("legacy extra");

        migrate_legacy_directory(&legacy, &current).expect("migration");

        // The current tree wins on conflicts.
        assert_eq!(fs::read(current.join("settings.json")).unwrap(), b"new");
        // Legacy-only entries are merged into the current tree.
        assert_eq!(fs::read(current.join("extra.json")).unwrap(), b"extra");
        // The legacy directory is preserved, moved aside rather than deleted.
        let aside = temporary.path().join("clamui.migrated");
        assert!(!legacy.exists());
        assert_eq!(fs::read(aside.join("settings.json")).unwrap(), b"old");
        assert_eq!(fs::read(aside.join("extra.json")).unwrap(), b"extra");
    }

    #[test]
    fn legacy_data_collision_migrates_past_the_old_five_aside_path_limit() {
        // A recreated legacy tree (for example after running an older build)
        // must not block startup once the five historical aside names are used.
        let temporary = tempfile::tempdir().expect("temp dir");
        let legacy = temporary.path().join("clamui");
        let current = temporary.path().join("linux-defender");
        fs::create_dir(&legacy).expect("legacy dir");
        fs::create_dir(&current).expect("current dir");
        fs::write(legacy.join("settings.json"), b"old").expect("legacy settings");
        fs::write(current.join("settings.json"), b"new").expect("current settings");
        fs::write(legacy.join("extra.json"), b"extra").expect("legacy extra");
        for suffix in [
            "migrated",
            "migrated-1",
            "migrated-2",
            "migrated-3",
            "migrated-4",
        ] {
            fs::create_dir(temporary.path().join(format!("clamui.{suffix}")))
                .expect("occupied aside path");
        }

        migrate_legacy_directory(&legacy, &current).expect("migration");

        assert_eq!(fs::read(current.join("extra.json")).unwrap(), b"extra");
        assert!(!legacy.exists());
        let aside = temporary.path().join("clamui.migrated-5");
        assert_eq!(fs::read(aside.join("settings.json")).unwrap(), b"old");
        assert_eq!(fs::read(aside.join("extra.json")).unwrap(), b"extra");

        // A later recreated legacy tree keeps finding a fresh aside path.
        fs::create_dir(&legacy).expect("recreated legacy dir");
        fs::write(legacy.join("newer.json"), b"newer").expect("newer legacy file");
        migrate_legacy_directory(&legacy, &current).expect("second migration");
        assert_eq!(fs::read(current.join("newer.json")).unwrap(), b"newer");
        assert!(temporary.path().join("clamui.migrated-6").exists());
    }

    #[test]
    fn legacy_data_symlink_is_rejected() {
        let temporary = tempfile::tempdir().expect("temp dir");
        let target = temporary.path().join("target");
        let legacy = temporary.path().join("clamui");
        std::os::unix::fs::symlink(&target, &legacy).expect("legacy symlink");

        assert!(
            migrate_legacy_directory(&legacy, &temporary.path().join("linux-defender")).is_err()
        );
        assert!(legacy.is_symlink());
    }

    #[test]
    fn jobs_are_isolated_and_unregistered_on_drop() {
        let paths = Paths {
            home: PathBuf::from("/tmp"),
            config_dir: PathBuf::from("/tmp/linux-defender-test"),
            data_dir: PathBuf::from("/tmp/linux-defender-data"),
        };
        let context = Context::with_paths(paths).expect("context");
        let scan = context.job("scan-a").expect("scan job");
        let update = context.job("update-b").expect("update job");
        assert!(context.cancel("scan-a"));
        assert!(scan.cancelled.load(Ordering::Acquire));
        assert!(!update.cancelled.load(Ordering::Acquire));
        drop(scan);
        assert!(context.job("scan-a").is_ok());
    }

    #[test]
    fn interrupt_latch_cancels_jobs_registered_after_signal() {
        let latch = Arc::new(AtomicBool::new(true));
        let context = Context::with_paths(Paths {
            home: PathBuf::from("/tmp"),
            config_dir: PathBuf::from("/tmp/linux-defender-interrupt-test"),
            data_dir: PathBuf::from("/tmp/linux-defender-interrupt-data"),
        })
        .expect("context")
        .with_interrupt_latch(Arc::clone(&latch));

        let job = context.job("scan-after-sigint").expect("job");
        assert!(context.interrupted());
        assert!(latch.load(Ordering::Acquire));
        assert!(job.cancelled.load(Ordering::Acquire));
    }

    #[test]
    fn sanitizers_remove_control_sequences_without_collapsing_text() {
        assert_eq!(
            sanitize_line("safe\n\u{1b}[31mred\u{1b}[0m\u{202e}"),
            "safe red"
        );
        assert_eq!(sanitize_text("safe\n\u{1b}[31mred\u{1b}[0m"), "safe\nred");
    }

    #[test]
    fn non_utf8_paths_round_trip_through_wire_encoding() {
        let path = PathBuf::from(std::ffi::OsString::from_vec(vec![
            b'/', b't', b'm', b'p', b'/', 0xff, b' ', b'%', b'x',
        ]));
        let wire = path_to_wire(&path);
        assert_eq!(wire, "file:///tmp/%FF%20%25x");
        assert_eq!(
            path_from_wire(&wire)
                .expect("decoded path")
                .as_os_str()
                .as_bytes(),
            path.as_os_str().as_bytes()
        );
    }

    #[test]
    fn path_wire_rejects_uri_authorities() {
        assert!(path_from_wire("file://host/tmp/item").is_err());
    }
    #[test]
    fn atomic_write_creates_missing_parent_directories_and_replaces() {
        let root = tempfile::tempdir().expect("create root");
        let target = root.path().join("nested/config/settings.json");
        atomic_write(&target, b"first", 0o600).expect("create nested file");
        assert_eq!(fs::read(&target).expect("read first"), b"first");
        atomic_write(&target, b"second", 0o600).expect("replace file");
        assert_eq!(fs::read(&target).expect("read second"), b"second");
        assert_eq!(
            fs::metadata(&target)
                .expect("metadata")
                .permissions()
                .mode()
                & 0o777,
            0o600
        );
    }

    #[test]
    fn atomic_write_follows_preexisting_symlink_prefix_but_rejects_symlink_child() {
        let root = tempfile::tempdir().expect("create root");
        let real = root.path().join("real");
        fs::create_dir(&real).expect("real directory");
        let link = root.path().join("link");
        std::os::unix::fs::symlink(&real, &link).expect("prefix symlink");
        let target = link.join("nested/file");
        atomic_write(&target, b"ok", 0o600).expect("existing symlink prefix");
        assert_eq!(fs::read(real.join("nested/file")).expect("target"), b"ok");

        let outside = root.path().join("outside");
        fs::create_dir(&outside).expect("outside directory");
        let bad = root.path().join("bad-link");
        std::os::unix::fs::symlink(&outside, &bad).expect("child symlink");
        let parent = File::open(root.path()).expect("open root");
        let name = CString::new("bad-link").expect("name");
        assert!(open_or_create_child_directory(&parent, &name).is_err());
        assert!(fs::read_dir(&outside).expect("outside").next().is_none());
    }
}
