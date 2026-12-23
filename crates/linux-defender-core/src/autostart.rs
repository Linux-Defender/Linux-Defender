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

fn launch_args_for(
    flatpak: bool,
    appimage: Option<&Path>,
    executable: Option<&Path>,
) -> AppResult<Vec<String>> {
    if flatpak {
        return Ok(vec![
            "flatpak".to_owned(),
            "run".to_owned(),
            FLATPAK_APP_ID.to_owned(),
        ]);
    }
    let executable = appimage
        .filter(|path| path.is_absolute())
        .or(executable)
        .ok_or_else(|| "The application executable could not be located.".to_owned())?;
    Ok(vec![executable.to_string_lossy().into_owned()])
}

fn launch_args() -> AppResult<Vec<String>> {
    let appimage = std::env::var_os("APPIMAGE").map(PathBuf::from);
    let executable = std::env::current_exe().ok();
    launch_args_for(is_flatpak(), appimage.as_deref(), executable.as_deref())
}

fn valid_arg(argument: &str) -> AppResult<()> {
    if argument.is_empty() {
        return Err("The login launch command is empty.".to_owned());
    }
    if argument.contains(['\n', '\r', '\0']) {
        return Err(
            "The login launch command contains an unsupported control character.".to_owned(),
        );
    }
    Ok(())
}

fn quote_exec(argument: &str) -> String {
    let mut quoted = String::with_capacity(argument.len() + 2);
    quoted.push('"');
    for character in argument.chars() {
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

fn format_exec(arguments: &[String]) -> AppResult<String> {
    if arguments.is_empty() {
        return Err("The login launch command is empty.".to_owned());
    }
    let mut parts = Vec::with_capacity(arguments.len());
    for argument in arguments {
        valid_arg(argument)?;
        parts.push(quote_exec(argument));
    }
    Ok(parts.join(" "))
}

fn desktop_entry(exec: &str) -> String {
    format!(
        "[Desktop Entry]\nType=Application\nName=Linux Defender\nComment={COMMENT}\nExec={exec}\nTerminal=false\nX-GNOME-Autostart-enabled=true\n"
    )
}

fn write_entry(path: &Path, arguments: &[String]) -> AppResult<()> {
    let exec = format_exec(arguments)?;
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|error| {
            format!(
                "Unable to create the autostart directory {}: {error}",
                parent.display()
            )
        })?;
    }
    let entry = desktop_entry(&exec);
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

fn apply_at(path: &Path, enabled: bool, arguments: &[String]) -> AppResult<()> {
    if enabled {
        write_entry(path, arguments)
    } else {
        remove_entry(path)
    }
}

/// Writes or removes the user autostart entry for the persisted preference.
pub(crate) fn apply(enabled: bool) -> AppResult<()> {
    let path = entry_path()?;
    if enabled {
        apply_at(&path, true, &launch_args()?)
    } else {
        apply_at(&path, false, &[])
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    fn single(value: &str) -> Vec<String> {
        vec![value.to_owned()]
    }

    #[test]
    fn quotes_reserved_exec_characters_once() {
        assert_eq!(
            quote_exec("/opt/My App/linux \"defender\" $HOME `whoami` 100%.AppImage"),
            "\"/opt/My App/linux \\\"defender\\\" \\$HOME \\`whoami\\` 100%%.AppImage\""
        );
    }

    #[test]
    fn flatpak_uses_three_arguments_not_one_quoted_command() {
        let arguments = launch_args_for(true, None, None).expect("flatpak arguments");
        assert_eq!(
            arguments,
            vec!["flatpak", "run", "io.github.linuxdefender.linuxdefender"]
        );
        let exec = format_exec(&arguments).expect("format");
        assert_eq!(
            exec,
            "\"flatpak\" \"run\" \"io.github.linuxdefender.linuxdefender\""
        );
        let entry = desktop_entry(&exec);
        assert!(
            entry.contains("Exec=\"flatpak\" \"run\" \"io.github.linuxdefender.linuxdefender\"\n")
        );
        assert!(!entry.contains("Exec=\"flatpak run "));
    }

    #[test]
    fn appimage_uses_the_image_path_as_one_argument() {
        let image = Path::new("/home/user/My 100% App.AppImage");
        let arguments = launch_args_for(
            false,
            Some(image),
            Some(Path::new("/usr/bin/linux-defender")),
        )
        .expect("appimage arguments");
        assert_eq!(arguments, vec!["/home/user/My 100% App.AppImage"]);
        let exec = format_exec(&arguments).expect("format");
        assert_eq!(exec, "\"/home/user/My 100%% App.AppImage\"");
    }

    #[test]
    fn native_uses_the_current_executable() {
        let arguments = launch_args_for(false, None, Some(Path::new("/usr/bin/linux-defender")))
            .expect("native arguments");
        assert_eq!(arguments, vec!["/usr/bin/linux-defender"]);
    }

    #[test]
    fn ignores_a_relative_appimage_path() {
        let arguments = launch_args_for(
            false,
            Some(Path::new("relative.AppImage")),
            Some(Path::new("/usr/bin/linux-defender")),
        )
        .expect("native fallback");
        assert_eq!(arguments, vec!["/usr/bin/linux-defender"]);
    }

    #[test]
    fn writes_a_complete_desktop_entry() {
        let directory = tempdir().expect("temp directory");
        let path = directory.path().join("autostart/linux-defender.desktop");
        write_entry(&path, &single("/usr/bin/linux-defender")).expect("write");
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
        apply_at(&path, true, &single("/usr/bin/linux-defender")).expect("enable");
        assert!(path.is_file());
        apply_at(&path, true, &single("/usr/bin/linux-defender")).expect("enable again");
        assert!(path.is_file());
        apply_at(&path, false, &[]).expect("disable");
        assert!(!path.exists());
        apply_at(&path, false, &[]).expect("disable again");
    }

    #[test]
    fn rewrites_the_command_in_place() {
        let directory = tempdir().expect("temp directory");
        let path = directory.path().join("linux-defender.desktop");
        apply_at(&path, true, &single("/old/linux-defender")).expect("old");
        apply_at(&path, true, &single("/new/linux-defender")).expect("new");
        let text = fs::read_to_string(&path).expect("read");
        assert!(text.contains("/new/linux-defender"));
        assert!(!text.contains("/old/linux-defender"));
    }

    #[test]
    fn rejects_control_characters_and_empty_arguments() {
        let directory = tempdir().expect("temp directory");
        let path = directory.path().join("linux-defender.desktop");
        assert!(apply_at(&path, true, &single("first\n[Desktop Action]")).is_err());
        assert!(apply_at(&path, true, &[]).is_err());
        assert!(apply_at(&path, true, &["flatpak".to_owned(), "bad\0arg".to_owned()]).is_err());
        assert!(!path.exists());
    }

    #[test]
    fn replaces_a_symlink_instead_of_following_it() {
        let directory = tempdir().expect("temp directory");
        let target = directory.path().join("target");
        fs::write(&target, b"do not touch").expect("target");
        let path = directory.path().join("linux-defender.desktop");
        std::os::unix::fs::symlink(&target, &path).expect("symlink");
        write_entry(&path, &single("/usr/bin/linux-defender")).expect("write");
        assert!(!fs::symlink_metadata(&path)
            .expect("metadata")
            .file_type()
            .is_symlink());
        assert_eq!(fs::read(&target).expect("target"), b"do not touch");
    }
}
