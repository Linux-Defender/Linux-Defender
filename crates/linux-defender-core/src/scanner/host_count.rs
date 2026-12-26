//! Host-side, bounded target inspection for Flatpak scans.

use std::collections::BTreeMap;
use std::ffi::OsString;
use std::io::{self, Read};
use std::os::fd::AsRawFd;
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::os::unix::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};

use super::{
    directory_regex, glob_regex, terminate_group, Exclusions, CLAMSCAN_DEFAULT_DIRECTORY_DEPTH,
};
use crate::common::watched_host_command;
use crate::AppResult;

const TARGET_TIMEOUT: Duration = Duration::from_secs(120);
const COLLECT_TIMEOUT: Duration = Duration::from_secs(30 * 60);
const POLL_INTERVAL: Duration = Duration::from_millis(25);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum EntryKind {
    Missing,
    File,
    Directory,
    Other,
}

/// Inspects the target on the host. The Flatpak sandbox cannot see most host
/// paths, so a local `Path::exists` check would reject valid scan targets.
pub(crate) fn probe(path: &Path, cancelled: &AtomicBool) -> AppResult<EntryKind> {
    let path = host_path(path)?;
    let mut command = find_command(&path)?;
    command.args(["-maxdepth", "0", "-printf", "%y"]);
    let mut output = Vec::new();
    run_stream(&mut command, cancelled, TARGET_TIMEOUT, &mut |bytes| {
        output.extend_from_slice(bytes);
        Ok(())
    })?;
    Ok(match output.as_slice() {
        b"" => EntryKind::Missing,
        b"f" => EntryKind::File,
        b"d" => EntryKind::Directory,
        _ => EntryKind::Other,
    })
}

/// Counts regular host files without collecting their names. This is only an
/// estimate: the filesystem and ClamAV's engine limits can change the result.
pub(super) fn count(
    path: &Path,
    recursive: bool,
    exclusions: &Exclusions,
    cancelled: &AtomicBool,
) -> AppResult<u64> {
    let path = host_path(path)?;
    let mut command = find_command(&path)?;
    command.args(find_expression(&path, recursive, exclusions, "1"));
    run_count(&mut command, cancelled, TARGET_TIMEOUT)
}

#[derive(Default)]
pub(super) struct HostSkips {
    pub excluded_directories: BTreeMap<usize, u64>,
    pub excluded_patterns: BTreeMap<usize, u64>,
    pub symlink_files: u64,
    pub symlink_directories: u64,
}

/// Reports paths that host traversal/ClamAV will not scan: excluded directory
/// and file matches plus file/directory symlinks. Runs a bounded host `find`
/// that emits only small markers, so names never enter the sandbox.
pub(super) fn skips(
    path: &Path,
    recursive: bool,
    exclusions: &Exclusions,
    cancelled: &AtomicBool,
) -> AppResult<HostSkips> {
    let path = host_path(path)?;
    let mut command = find_command(&path)?;
    command.args(skip_expression(&path, recursive, exclusions));
    let mut result = HostSkips::default();
    let mut pending = Vec::new();
    run_stream(&mut command, cancelled, TARGET_TIMEOUT, &mut |bytes| {
        pending.extend_from_slice(bytes);
        while let Some(index) = pending.iter().position(|byte| *byte == 0) {
            let record: Vec<u8> = pending.drain(..=index).collect();
            parse_skip_record(&record[..record.len() - 1], &mut result)?;
        }
        Ok(())
    })?;
    if !pending.is_empty() {
        return Err("Malformed host skip output".into());
    }
    Ok(result)
}

fn skip_expression(path: &Path, recursive: bool, exclusions: &Exclusions) -> Vec<String> {
    let mut args = vec![
        "-regextype".into(),
        "posix-extended".into(),
        "-maxdepth".into(),
        if recursive {
            CLAMSCAN_DEFAULT_DIRECTORY_DEPTH.to_string()
        } else {
            "1".into()
        },
    ];
    let mut first = true;
    if !exclusions.directories.is_empty() {
        args.extend(["(".into(), "-type".into(), "d".into(), "(".into()]);
        for (index, directory) in exclusions.directories.iter().enumerate() {
            if index != 0 {
                args.push("-o".into());
            }
            args.extend([
                "-regex".into(),
                format!(
                    ".*({}).*",
                    directory_regex(directory, path).to_string_lossy()
                ),
                "-printf".into(),
                format!("D{index}\\0"),
            ]);
        }
        args.extend([")".into(), "-prune".into(), ")".into()]);
        first = false;
    }
    if !exclusions.patterns.is_empty() {
        if !first {
            args.push("-o".into());
        }
        args.extend(["(".into(), "-type".into(), "f".into(), "(".into()]);
        for (index, pattern) in exclusions.patterns.iter().enumerate() {
            if index != 0 {
                args.push("-o".into());
            }
            args.extend([
                "-regex".into(),
                format!(".*({}).*", file_pattern_regex(pattern)),
                "-printf".into(),
                format!("F{index}\\0"),
            ]);
        }
        args.extend([")".into(), ")".into()]);
        first = false;
    }
    // File symlinks: -xtype follows the link just for classification. Skip if
    // the link name/path matches an excluded pattern, mirroring walk_targets.
    if !first {
        args.push("-o".into());
    }
    args.extend(["-type".into(), "l".into(), "-xtype".into(), "f".into()]);
    for pattern in &exclusions.patterns {
        args.extend([
            "!".into(),
            "-regex".into(),
            format!(".*({}).*", file_pattern_regex(pattern)),
        ]);
    }
    args.extend(["-printf".into(), "Sf\\0".into()]);
    // Directory symlinks.
    args.push("-o".into());
    args.extend(["-type".into(), "l".into(), "-xtype".into(), "d".into()]);
    for directory in &exclusions.directories {
        args.extend([
            "!".into(),
            "-regex".into(),
            format!(
                ".*({}).*",
                directory_regex(directory, path).to_string_lossy()
            ),
        ]);
    }
    args.extend(["-printf".into(), "Sd\\0".into()]);
    args
}

fn parse_skip_record(record: &[u8], result: &mut HostSkips) -> AppResult<()> {
    match record {
        b"" => Ok(()),
        b"Sf" => {
            result.symlink_files = result.symlink_files.saturating_add(1);
            Ok(())
        }
        b"Sd" => {
            result.symlink_directories = result.symlink_directories.saturating_add(1);
            Ok(())
        }
        _ if record.len() > 1 && record[0] == b'D' => {
            let index = std::str::from_utf8(&record[1..])
                .ok()
                .and_then(|value| value.parse::<usize>().ok())
                .ok_or_else(|| "Malformed host skip output".to_owned())?;
            *result.excluded_directories.entry(index).or_default() += 1;
            Ok(())
        }
        _ if record.len() > 1 && record[0] == b'F' => {
            let index = std::str::from_utf8(&record[1..])
                .ok()
                .and_then(|value| value.parse::<usize>().ok())
                .ok_or_else(|| "Malformed host skip output".to_owned())?;
            *result.excluded_patterns.entry(index).or_default() += 1;
            Ok(())
        }
        _ => Err("Malformed host skip output".into()),
    }
}

#[derive(Default)]
pub(super) struct CollectedPaths {
    pub file_paths: Vec<PathBuf>,
    /// Files on FUSE mounts. clamd cannot inspect these through a passed
    /// descriptor, so the caller scans them in a separate stream phase.
    pub stream_paths: Vec<PathBuf>,
    /// Non-excluded directories below the root, within the ClamAV depth limit.
    pub directories: u64,
    /// Whether the starting path itself is a directory, so the caller can count
    /// the root the same way `count_targets` does.
    pub root_is_directory: bool,
}

/// Enumerates regular host files for clamd, which must receive paths it can
/// open from the host rather than sandbox-local paths.
pub(super) fn collect(
    path: &Path,
    recursive: bool,
    exclusions: &Exclusions,
    cancelled: &AtomicBool,
) -> AppResult<CollectedPaths> {
    let path = host_path(path)?;
    let mut command = find_command(&path)?;
    command.args(collect_expression(&path, recursive, exclusions));
    let mut pending = Vec::new();
    let mut collected = CollectedPaths::default();
    let mut pending_type: Option<OsString> = None;
    let max_directory_depth = if recursive {
        CLAMSCAN_DEFAULT_DIRECTORY_DEPTH - 1
    } else {
        0
    };
    run_stream(&mut command, cancelled, COLLECT_TIMEOUT, &mut |bytes| {
        pending.extend_from_slice(bytes);
        while let Some(index) = pending.iter().position(|byte| *byte == 0) {
            let record: Vec<u8> = pending.drain(..=index).collect();
            let value = &record[..record.len() - 1];
            if let Some(fstype) = pending_type.take() {
                let file = PathBuf::from(OsString::from_vec(value.to_vec()));
                if fstype.as_bytes().starts_with(b"fuse") {
                    collected.stream_paths.push(file);
                } else {
                    collected.file_paths.push(file);
                }
                continue;
            }
            if let Some(digits) = value.strip_prefix(b"D") {
                if !digits.is_empty() && digits.iter().all(u8::is_ascii_digit) {
                    let depth = std::str::from_utf8(digits)
                        .ok()
                        .and_then(|value| value.parse::<usize>().ok())
                        .ok_or_else(|| "Malformed host target list output".to_owned())?;
                    if depth == 0 {
                        collected.root_is_directory = true;
                    } else if depth <= max_directory_depth {
                        collected.directories = collected.directories.saturating_add(1);
                    }
                    continue;
                }
            }
            pending_type = Some(OsString::from_vec(value.to_vec()));
        }
        Ok(())
    })?;
    if !pending.is_empty() || pending_type.is_some() {
        return Err("Malformed host target list output".into());
    }
    Ok(collected)
}

fn collect_expression(path: &Path, recursive: bool, exclusions: &Exclusions) -> Vec<String> {
    let mut args = vec![
        "-regextype".into(),
        "posix-extended".into(),
        "-maxdepth".into(),
        if recursive {
            CLAMSCAN_DEFAULT_DIRECTORY_DEPTH.to_string()
        } else {
            "1".into()
        },
    ];
    if !exclusions.directories.is_empty() {
        args.extend(["(".into(), "-type".into(), "d".into(), "(".into()]);
        for (index, directory) in exclusions.directories.iter().enumerate() {
            if index != 0 {
                args.push("-o".into());
            }
            args.extend([
                "-regex".into(),
                format!(
                    ".*({}).*",
                    directory_regex(directory, path).to_string_lossy()
                ),
            ]);
        }
        args.extend([")".into(), "-prune".into(), ")".into(), "-o".into()]);
    }
    args.extend([
        "(".into(),
        "-type".into(),
        "d".into(),
        "-printf".into(),
        "D%d\\0".into(),
        ")".into(),
        "-o".into(),
        "(".into(),
        "-type".into(),
        "f".into(),
    ]);
    for pattern in &exclusions.patterns {
        args.extend([
            "!".into(),
            "-regex".into(),
            format!(".*({}).*", file_pattern_regex(pattern)),
        ]);
    }
    args.extend(["-printf".into(), "%F\\0%p\\0".into(), ")".into()]);
    args
}

pub(crate) fn host_path(path: &Path) -> AppResult<PathBuf> {
    if path.is_absolute() {
        return Ok(path.to_path_buf());
    }
    std::env::current_dir()
        .map(|cwd| cwd.join(path))
        .map_err(|error| format!("Unable to resolve the host working directory: {error}"))
}

fn find_command(path: &Path) -> AppResult<Command> {
    // GNU find treats a starting point beginning with '-' as an expression.
    // Do not rewrite it: doing so would change the paths used by exclusions.
    if path.as_os_str().as_bytes().first() == Some(&b'-') {
        return Err("Host target inspection needs an unambiguous starting path".into());
    }
    let mut command = watched_host_command("find", &["-H".into()]);
    command.arg(path);
    Ok(command)
}

fn find_expression(
    path: &Path,
    recursive: bool,
    exclusions: &Exclusions,
    format: &str,
) -> Vec<String> {
    let mut args = vec![
        "-regextype".into(),
        "posix-extended".into(),
        "-maxdepth".into(),
        if recursive {
            CLAMSCAN_DEFAULT_DIRECTORY_DEPTH.to_string()
        } else {
            "1".into()
        },
    ];
    if !exclusions.directories.is_empty() {
        args.extend(["(".into(), "-type".into(), "d".into(), "(".into()]);
        for (index, directory) in exclusions.directories.iter().enumerate() {
            if index != 0 {
                args.push("-o".into());
            }
            args.extend([
                "-regex".into(),
                format!(
                    ".*({}).*",
                    directory_regex(directory, path).to_string_lossy()
                ),
            ]);
        }
        args.extend([")".into(), "-prune".into(), ")".into(), "-o".into()]);
    }
    args.extend(["(".into(), "-type".into(), "f".into()]);
    for pattern in &exclusions.patterns {
        args.extend([
            "!".into(),
            "-regex".into(),
            format!(".*({}).*", file_pattern_regex(pattern)),
        ]);
    }
    args.extend(["-printf".into(), format.into(), ")".into()]);
    args
}

fn file_pattern_regex(pattern: &str) -> String {
    if pattern.contains('/') || pattern.contains('\\') {
        glob_regex(pattern)
    } else {
        // Match a basename at any depth, mirroring is_excluded's name check.
        format!("(^|.*/){}", glob_regex(pattern).trim_start_matches('^'))
    }
}

fn add_markers(total: &mut u64, bytes: &[u8]) -> AppResult<()> {
    if bytes.iter().any(|byte| *byte != b'1') {
        return Err("Malformed host file count output".into());
    }
    *total = total
        .checked_add(bytes.len() as u64)
        .ok_or_else(|| "Host file count overflow".to_owned())?;
    Ok(())
}

fn run_count(command: &mut Command, cancelled: &AtomicBool, timeout: Duration) -> AppResult<u64> {
    let mut total = 0_u64;
    run_stream(command, cancelled, timeout, &mut |bytes| {
        add_markers(&mut total, bytes)
    })?;
    Ok(total)
}

fn run_stream(
    command: &mut Command,
    cancelled: &AtomicBool,
    timeout: Duration,
    consume: &mut dyn FnMut(&[u8]) -> AppResult<()>,
) -> AppResult<()> {
    if cancelled.load(Ordering::Acquire) {
        return Err("Host target inspection cancelled".into());
    }
    command
        .process_group(0)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null());
    let mut child = command
        .spawn()
        .map_err(|error| format!("Unable to start host target inspection: {error}"))?;
    let result = (|| {
        let mut stdout = child
            .stdout
            .take()
            .ok_or_else(|| "Unable to capture host target inspection".to_owned())?;
        let fd = stdout.as_raw_fd();
        // Nonblocking reads keep cancellation and the deadline effective even
        // when find or a descendant keeps the pipe open without writing.
        let flags = unsafe { libc::fcntl(fd, libc::F_GETFL) };
        if flags < 0 || unsafe { libc::fcntl(fd, libc::F_SETFL, flags | libc::O_NONBLOCK) } < 0 {
            return Err(format!(
                "Unable to read host target inspection: {}",
                io::Error::last_os_error()
            ));
        }
        let started = Instant::now();
        let mut status = None;
        let mut closed = false;
        let mut buffer = [0_u8; 8192];
        loop {
            if cancelled.load(Ordering::Acquire) {
                return Err("Host target inspection cancelled".into());
            }
            if started.elapsed() >= timeout {
                return Err("Host target inspection timed out".into());
            }
            if status.is_none() {
                status = child.try_wait().map_err(|error| {
                    format!("Unable to wait for host target inspection: {error}")
                })?;
            }
            if let Some(exit) = status {
                // GNU find can report inaccessible paths while still listing other files.
                if !matches!(exit.code(), Some(0 | 1)) {
                    return Err(format!("Host target inspection failed: {exit}"));
                }
                if closed {
                    return Ok(());
                }
            }
            let mut pollfd = libc::pollfd {
                fd: if closed { -1 } else { fd },
                events: libc::POLLIN,
                revents: 0,
            };
            let remaining = timeout.saturating_sub(started.elapsed()).min(POLL_INTERVAL);
            let ready = unsafe { libc::poll(&mut pollfd, 1, remaining.as_millis() as i32) };
            if ready < 0 {
                let error = io::Error::last_os_error();
                if error.kind() == io::ErrorKind::Interrupted {
                    continue;
                }
                return Err(format!("Unable to poll host target inspection: {error}"));
            }
            if ready == 0 || closed {
                continue;
            }
            match stdout.read(&mut buffer) {
                Ok(0) => closed = true,
                Ok(length) => consume(&buffer[..length])?,
                Err(error)
                    if matches!(
                        error.kind(),
                        io::ErrorKind::WouldBlock | io::ErrorKind::Interrupted
                    ) => {}
                Err(error) => {
                    return Err(format!("Unable to read host target inspection: {error}"));
                }
            }
        }
    })();
    if result.is_err() {
        terminate_group(&mut child);
        let _ = child.wait();
    }
    result
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::ffi::OsString;
    use std::fs;
    use std::os::unix::ffi::OsStringExt;
    use std::os::unix::fs::{symlink, PermissionsExt};

    #[test]
    fn markers_stream_across_chunks_without_retaining_output() {
        let mut total = 0;

        add_markers(&mut total, b"111").unwrap();
        add_markers(&mut total, b"").unwrap();
        add_markers(&mut total, b"11").unwrap();
        assert_eq!(total, 5);
    }

    #[test]
    fn process_accepts_well_formed_output_with_exit_one() {
        let cancelled = AtomicBool::new(false);
        let mut partial = Command::new("sh");
        partial.args(["-c", "printf 111; exit 1"]);
        assert_eq!(
            run_count(&mut partial, &cancelled, Duration::from_secs(5)).unwrap(),
            3
        );
        assert_eq!(
            run_count(
                &mut Command::new("false"),
                &cancelled,
                Duration::from_secs(5)
            )
            .unwrap(),
            0
        );
    }

    #[test]
    fn process_rejects_malformed_output_with_exit_one() {
        let mut malformed = Command::new("sh");
        malformed.args(["-c", "printf 111; (sleep 0.1; printf x) & exit 1"]);
        assert!(run_count(
            &mut malformed,
            &AtomicBool::new(false),
            Duration::from_secs(5)
        )
        .is_err());
    }

    #[test]
    fn process_rejects_fatal_exit_signal_and_spawn_failure() {
        let cancelled = AtomicBool::new(false);
        let mut fatal = Command::new("sh");
        fatal.args(["-c", "printf 111; exit 2"]);
        assert!(run_count(&mut fatal, &cancelled, Duration::from_secs(5)).is_err());

        let mut signalled = Command::new("sh");
        signalled.args(["-c", "kill -TERM $$"]);
        assert!(run_count(&mut signalled, &cancelled, Duration::from_secs(5)).is_err());

        let fixture = tempfile::tempdir().unwrap();
        let mut missing = Command::new(fixture.path().join("missing-command"));
        assert!(run_count(&mut missing, &cancelled, Duration::from_secs(5)).is_err());
    }

    #[test]
    fn host_count_keeps_accessible_files_when_a_directory_is_unreadable() {
        let root_user = unsafe { libc::geteuid() } == 0;
        let fixture = if root_user {
            tempfile::tempdir_in("/tmp").unwrap()
        } else {
            tempfile::tempdir().unwrap()
        };
        fs::set_permissions(fixture.path(), fs::Permissions::from_mode(0o755)).unwrap();
        let root = fixture.path().join("root");
        fs::create_dir(&root).unwrap();
        fs::set_permissions(&root, fs::Permissions::from_mode(0o755)).unwrap();
        fs::write(root.join("before"), b"").unwrap();
        let restricted = root.join("restricted");
        fs::create_dir(&restricted).unwrap();
        fs::write(restricted.join("hidden"), b"").unwrap();
        fs::write(root.join("after"), b"").unwrap();
        fs::set_permissions(&restricted, fs::Permissions::from_mode(0o000)).unwrap();

        let mut command = Command::new("find");
        command.arg("-H").arg(&root).args(find_expression(
            &root,
            true,
            &Exclusions::default(),
            "1",
        ));
        if root_user {
            command.gid(65534).uid(65534);
        }
        let result = run_count(
            &mut command,
            &AtomicBool::new(false),
            Duration::from_secs(5),
        );
        fs::set_permissions(&restricted, fs::Permissions::from_mode(0o755)).unwrap();
        assert_eq!(result.unwrap(), 2);
    }

    #[test]
    fn process_timeout_terminates_a_silent_child() {
        let mut command = Command::new("sleep");
        command.arg("60");
        assert!(run_count(
            &mut command,
            &AtomicBool::new(false),
            Duration::from_millis(50)
        )
        .is_err());
    }

    #[test]
    fn process_cancellation_terminates_a_silent_child() {
        let cancelled = AtomicBool::new(false);
        std::thread::scope(|scope| {
            scope.spawn(|| {
                std::thread::sleep(Duration::from_millis(50));
                cancelled.store(true, Ordering::Release);
            });
            let mut command = Command::new("sleep");
            command.arg("60");
            assert!(run_count(&mut command, &cancelled, Duration::from_secs(5)).is_err());
        });
    }

    #[test]
    fn markers_reject_malformed_output_and_overflow() {
        assert!(add_markers(&mut 0, b"11\n").is_err());
        let mut total = u64::MAX;
        assert!(add_markers(&mut total, b"1").is_err());
    }

    #[test]
    fn host_count_respects_exclusions_hidden_files_and_symlinks() {
        let fixture = tempfile::tempdir().unwrap();
        let root = fixture.path().join("root");
        fs::create_dir_all(root.join(".hidden")).unwrap();
        fs::create_dir_all(root.join("skipdir")).unwrap();
        fs::write(root.join("plain"), b"").unwrap();
        fs::write(root.join("skip.tmp"), b"").unwrap();
        fs::write(root.join(".hidden/keep"), b"").unwrap();
        fs::write(root.join(".hidden/skip-name"), b"").unwrap();
        fs::write(root.join(".hidden/keep-name"), b"").unwrap();
        fs::write(root.join("skipdir/ignored"), b"").unwrap();
        fs::write(
            root.join(OsString::from_vec(b"raw-\xff\nname".to_vec())),
            b"",
        )
        .unwrap();
        symlink(root.join("plain"), root.join("child-link")).unwrap();
        let link = fixture.path().join("root-link");
        symlink(&root, &link).unwrap();
        let exclusions = Exclusions {
            directories: vec!["skipdir".into()],
            patterns: vec!["*.tmp".into(), "skip-name".into()],
            ..Exclusions::default()
        };
        let cancelled = AtomicBool::new(false);
        assert_eq!(count(&link, true, &exclusions, &cancelled).unwrap(), 4);
        assert_eq!(count(&link, false, &exclusions, &cancelled).unwrap(), 2);
        assert_eq!(
            count(&root.join("child-link"), true, &exclusions, &cancelled).unwrap(),
            1
        );
    }

    #[test]
    fn non_utf8_starting_path_is_preserved() {
        let fixture = tempfile::tempdir().unwrap();
        let root = fixture
            .path()
            .join(OsString::from_vec(b"raw-\xff".to_vec()));
        fs::create_dir(&root).unwrap();
        fs::write(root.join("file"), b"").unwrap();
        assert_eq!(
            count(&root, true, &Exclusions::default(), &AtomicBool::new(false)).unwrap(),
            1
        );
    }

    #[test]
    fn recursive_count_stops_at_clamscan_default_depth() {
        let fixture = tempfile::tempdir().unwrap();
        let mut dir = fixture.path().to_path_buf();
        for depth in 1..=15 {
            dir.push("d");
            fs::create_dir(&dir).unwrap();
            if depth == 14 || depth == 15 {
                fs::write(dir.join("file"), b"").unwrap();
            }
        }
        assert_eq!(
            count(
                fixture.path(),
                true,
                &Exclusions::default(),
                &AtomicBool::new(false)
            )
            .unwrap(),
            1
        );
        let collected = collect(
            fixture.path(),
            true,
            &Exclusions::default(),
            &AtomicBool::new(false),
        )
        .unwrap();
        assert_eq!(collected.file_paths.len(), 1);
        assert_eq!(
            collected.directories, 14,
            "d1..d14 are scanned; a depth-15 directory is not counted by clamscan"
        );
        assert!(collected.root_is_directory);
    }

    #[test]
    fn missing_target_returns_zero_and_pre_cancelled_count_is_an_error() {
        let fixture = tempfile::tempdir().unwrap();
        assert_eq!(
            count(
                &fixture.path().join("missing"),
                true,
                &Exclusions::default(),
                &AtomicBool::new(false)
            )
            .unwrap(),
            0
        );
        assert!(count(
            fixture.path(),
            true,
            &Exclusions::default(),
            &AtomicBool::new(true)
        )
        .is_err());
    }

    #[test]
    fn probe_distinguishes_files_directories_and_missing_targets() {
        let fixture = tempfile::tempdir().unwrap();
        let file = fixture.path().join("file");
        fs::write(&file, b"").unwrap();
        let cancelled = AtomicBool::new(false);
        assert_eq!(probe(&file, &cancelled).unwrap(), EntryKind::File);
        assert_eq!(
            probe(fixture.path(), &cancelled).unwrap(),
            EntryKind::Directory
        );
        assert_eq!(
            probe(&fixture.path().join("missing"), &cancelled).unwrap(),
            EntryKind::Missing
        );
    }

    #[test]
    fn collect_preserves_non_utf8_paths_and_exclusions() {
        let fixture = tempfile::tempdir().unwrap();
        let root = fixture.path().join("root");
        fs::create_dir(&root).unwrap();
        let odd = root.join(OsString::from_vec(b"raw-\xff\nname".to_vec()));
        fs::write(&odd, b"").unwrap();
        fs::write(root.join("plain"), b"").unwrap();
        fs::create_dir(root.join("skipdir")).unwrap();
        fs::write(root.join("skipdir/ignored"), b"").unwrap();
        fs::create_dir(root.join("keepdir")).unwrap();
        let exclusions = Exclusions {
            directories: vec!["skipdir".into()],
            patterns: Vec::new(),
            ..Exclusions::default()
        };
        let paths = collect(&root, true, &exclusions, &AtomicBool::new(false)).unwrap();
        assert_eq!(paths.file_paths.len(), 2);
        assert!(paths.stream_paths.is_empty());
        assert_eq!(paths.directories, 1, "keepdir is counted, skipdir is not");
        assert!(paths.root_is_directory);
        assert!(paths.file_paths.contains(&odd));
        assert!(paths.file_paths.contains(&root.join("plain")));
    }
    #[test]
    fn host_skips_report_rules_and_symlinks() {
        let fixture = tempfile::tempdir().unwrap();
        let root = fixture.path().join("root");
        fs::create_dir_all(root.join("skipdir")).unwrap();
        fs::create_dir_all(root.join("keepdir")).unwrap();
        fs::write(root.join("plain"), b"").unwrap();
        fs::write(root.join("skip.tmp"), b"").unwrap();
        fs::write(root.join("skipdir/inside"), b"").unwrap();
        symlink(root.join("plain"), root.join("file-link")).unwrap();
        symlink(root.join("keepdir"), root.join("dir-link")).unwrap();
        let exclusions = Exclusions {
            directories: vec!["skipdir".into()],
            directory_labels: vec!["skipdir".into()],
            patterns: vec!["*.tmp".into()],
            pattern_labels: vec!["*.tmp".into()],
            ..Exclusions::default()
        };
        let skips = skips(&root, true, &exclusions, &AtomicBool::new(false)).unwrap();
        assert_eq!(skips.excluded_directories.get(&0), Some(&1));
        assert_eq!(skips.excluded_patterns.get(&0), Some(&1));
        assert_eq!(skips.symlink_files, 1);
        assert_eq!(skips.symlink_directories, 1);
    }
}
