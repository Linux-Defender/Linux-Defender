//! Start Linux Defender when the user signs in.
//!
//! The preference writes a freedesktop autostart entry owned by the current
//! user. Disabling the preference removes that entry. Inside Flatpak the host
//! session reads the host configuration directory, so the entry goes to the
//! real `$HOME/.config/autostart` and starts the app through `flatpak run`.

use std::fs;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::path::{Path, PathBuf};

use crate::common::is_flatpak;
use crate::AppResult;

pub(crate) const SETTING_KEY: &str = "launch_at_login";
pub(crate) const FILE_NAME: &str = "linux-defender.desktop";
const FLATPAK_APP_ID: &str = "io.github.linuxdefender.linuxdefender";
const COMMENT: &str = "Start Linux Defender when you sign in";

fn home_dir() -> AppResult<PathBuf> {
    std::env::var_os("HOME")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .ok_or_else(|| "The home directory is not available.".to_owned())
}

/// The host session reads the real home directory, not the Flatpak-sandbox copy.
/// This mirrors the scheduler's host config lookup so a saved entry lands where
/// the desktop's autostart manager actually looks.
fn host_config_dir() -> Option<PathBuf> {
    // `host::run_host` adds the `flatpak-spawn --host` prefix itself.
    let args = [
        "-c".to_owned(),
        "printf '%s' \"${XDG_CONFIG_HOME:-$HOME/.config}\"".to_owned(),
    ];
    let output = crate::host::run_host("sh", &args, Some(5)).ok()?;
    if !output.status.success() {
        return None;
    }
    let value = String::from_utf8_lossy(&output.stdout).trim().to_owned();
    (!value.is_empty()).then(|| PathBuf::from(value))
}

fn configuration_dir() -> AppResult<PathBuf> {
    if is_flatpak() {
        return match host_config_dir() {
            Some(path) => Ok(path),
            None => Ok(home_dir()?.join(".config")),
        };
    }
    if let Some(path) = std::env::var_os("XDG_CONFIG_HOME") {
        let path = PathBuf::from(path);
        if path.is_absolute() {
            return Ok(path);
        }
    }
    Ok(home_dir()?.join(".config"))
}

pub(crate) fn entry_path() -> AppResult<PathBuf> {
    Ok(configuration_dir()?.join("autostart").join(FILE_NAME))
}

fn launch_command() -> AppResult<String> {
    if is_flatpak() {
        return Ok(format!("flatpak run {FLATPAK_APP_ID}"));
    }
    let executable = std::env::var_os("APPIMAGE")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .or_else(|| std::env::current_exe().ok())
        .ok_or_else(|| "The application executable could not be located.".to_owned())?;
    Ok(executable.to_string_lossy().into_owned())
}

fn valid_command(command: &str) -> AppResult<()> {
    if command.is_empty() {
        return Err("The login launch command is empty.".to_owned());
    }
    if command.contains(['\n', '\r', '\0']) {
        return Err(
            "The login launch command contains an unsupported control character.".to_owned(),
        );
    }
    Ok(())
}

fn quote_exec(command: &str) -> String {
    let mut quoted = String::with_capacity(command.len() + 2);
    quoted.push('"');
    for character in command.chars() {
        match character {
            '\\' | '"' | '`' | '$' => {
                quoted.push('\\');
                quoted.push(character);
            }
            '%' => quoted.push_str("%%"),
            _ => quoted.push(character),
        }
    }
    quoted.push('"');
    quoted
}

fn desktop_entry(command: &str) -> String {
    format!(
        "[Desktop Entry]\nType=Application\nName=Linux Defender\nComment={COMMENT}\nExec={}\nTerminal=false\nX-GNOME-Autostart-enabled=true\n",
        quote_exec(command)
    )
}

fn write_entry(path: &Path, command: &str) -> AppResult<()> {
    valid_command(command)?;
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|error| {
            format!(
                "Unable to create the autostart directory {}: {error}",
                parent.display()
            )
        })?;
    }
    let entry = desktop_entry(command);
    // A stale symlink at the destination would redirect the write; removing it
    // first keeps every entry a regular file owned by this user.
    if let Ok(metadata) = fs::symlink_metadata(path) {
        if metadata.file_type().is_symlink() {
            fs::remove_file(path).map_err(|error| {
                format!(
                    "Unable to replace the autostart symlink {}: {error}",
                    path.display()
                )
            })?;
        }
    }
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create(true)
        .truncate(true)
        .mode(0o644)
        .open(path)
        .map_err(|error| {
            format!(
                "Unable to write the autostart entry {}: {error}",
                path.display()
            )
        })?;
    file.write_all(entry.as_bytes())
        .and_then(|()| file.sync_all())
        .map_err(|error| {
            format!(
                "Unable to write the autostart entry {}: {error}",
                path.display()
            )
        })
}

fn remove_entry(path: &Path) -> AppResult<()> {
    match fs::remove_file(path) {
        Ok(()) => Ok(()),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
        Err(error) => Err(format!(
            "Unable to remove the autostart entry {}: {error}",
            path.display()
        )),
    }
}

fn apply_at(path: &Path, enabled: bool, command: &str) -> AppResult<()> {
    if enabled {
        write_entry(path, command)
    } else {
        remove_entry(path)
    }
}

/// Writes or removes the user autostart entry for the persisted preference.
pub(crate) fn apply(enabled: bool) -> AppResult<()> {
    let path = entry_path()?;
    if enabled {
        apply_at(&path, true, &launch_command()?)
    } else {
        apply_at(&path, false, "")
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn quotes_reserved_exec_characters_once() {
        assert_eq!(
            quote_exec("/opt/My App/linux \"defender\" $HOME `whoami` 100%.AppImage"),
            "\"/opt/My App/linux \\\"defender\\\" \\$HOME \\`whoami\\` 100%%.AppImage\""
        );
    }

    #[test]
    fn writes_a_complete_desktop_entry() {
        let directory = tempdir().expect("temp directory");
        let path = directory.path().join("autostart/linux-defender.desktop");
        write_entry(&path, "/usr/bin/linux-defender").expect("write");
        let text = fs::read_to_string(&path).expect("read");
        assert!(text.starts_with("[Desktop Entry]\nType=Application\n"));
        assert!(text.contains("Name=Linux Defender\n"));
        assert!(text.contains("Exec=\"/usr/bin/linux-defender\"\n"));
        assert!(text.contains("Terminal=false\n"));
        assert!(text.contains("X-GNOME-Autostart-enabled=true\n"));
        assert_eq!(text.matches("Exec=").count(), 1);
    }

    #[test]
    fn enabling_and_disabling_is_idempotent() {
        let directory = tempdir().expect("temp directory");
        let path = directory.path().join("autostart/linux-defender.desktop");
        apply_at(&path, true, "/usr/bin/linux-defender").expect("enable");
        assert!(path.is_file());
        apply_at(&path, true, "/usr/bin/linux-defender").expect("enable again");
        assert!(path.is_file());
        apply_at(&path, false, "").expect("disable");
        assert!(!path.exists());
        apply_at(&path, false, "").expect("disable again");
    }

    #[test]
    fn rewrites_the_command_in_place() {
        let directory = tempdir().expect("temp directory");
        let path = directory.path().join("linux-defender.desktop");
        apply_at(&path, true, "/old/linux-defender").expect("old");
        apply_at(&path, true, "/new/linux-defender").expect("new");
        let text = fs::read_to_string(&path).expect("read");
        assert!(text.contains("/new/linux-defender"));
        assert!(!text.contains("/old/linux-defender"));
    }

    #[test]
    fn rejects_control_characters_and_empty_commands() {
        let directory = tempdir().expect("temp directory");
        let path = directory.path().join("linux-defender.desktop");
        assert!(apply_at(&path, true, "first\n[Desktop Action]").is_err());
        assert!(apply_at(&path, true, "").is_err());
        assert!(!path.exists());
    }

    #[test]
    fn replaces_a_symlink_instead_of_following_it() {
        let directory = tempdir().expect("temp directory");
        let target = directory.path().join("target");
        fs::write(&target, b"do not touch").expect("target");
        let path = directory.path().join("linux-defender.desktop");
        std::os::unix::fs::symlink(&target, &path).expect("symlink");
        write_entry(&path, "/usr/bin/linux-defender").expect("write");
        assert!(!fs::symlink_metadata(&path)
            .expect("metadata")
            .file_type()
            .is_symlink());
        assert_eq!(fs::read(&target).expect("target"), b"do not touch");
    }
}
