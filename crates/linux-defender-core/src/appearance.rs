//! Appearance themes and the optional user stylesheet (upstream ClamUI #560).
//!
//! Built-in themes are pure CSS in the desktop bundle. This module only owns
//! the user stylesheet: it lists the `.css` files in the themes folder, reads
//! one safely, and creates a commented template on first use. It never follows
//! a path out of the themes folder and never opens a named pipe, because a
//! stylesheet read must not block the app. The sandboxed CSP still blocks
//! scripts and remote fonts, images, and imports, so a stylesheet cannot turn
//! into code or a network client.

use serde_json::{json, Value};
use std::{
    fs,
    io::Read,
    path::{Path, PathBuf},
};

/// Longest stylesheet the UI will load.
pub const MAX_BYTES: u64 = 256 * 1024;
/// Environment switch that disables every user stylesheet.
pub const DISABLE_ENV: &str = "LINUX_DEFENDER_NO_CUSTOM_CSS";
const TEMPLATE_NAME: &str = "custom.css";

const TEMPLATE: &str = r#"/* Linux Defender custom stylesheet.
 *
 * This file is loaded after the built-in theme and the system accent. It is
 * plain CSS, so it cannot run code or load remote resources: the application
 * CSP blocks scripts, remote fonts, images, and @import.
 *
 * The theme variables are a semi-stable interface. They are documented in the
 * Appearance guide on the website. Override them on :root, for example:
 *
 *   :root {
 *     --accent: #7a4f16;
 *     --accent-hover: #5f3c10;
 *     --accent-fg: #ffffff;
 *   }
 *
 * Reopen the Appearance settings or switch themes to reload this file.
 */
"#;

fn themes_dir(ctx: &crate::Context) -> PathBuf {
    ctx.paths.config_dir.join("themes")
}

fn disabled() -> bool {
    std::env::var_os(DISABLE_ENV).is_some_and(|value| !value.is_empty())
}

fn valid_name(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 128
        && name.ends_with(".css")
        && !name.starts_with('.')
        && !name.contains('/')
        && !name.contains('\\')
        && !name.contains('\0')
        && Path::new(name).components().count() == 1
}

/// Reads a stylesheet without ever blocking on a FIFO or escaping the folder.
fn read_stylesheet(ctx: &crate::Context, name: &str) -> crate::AppResult<String> {
    if disabled() {
        return Err("Custom stylesheets are disabled in this environment.".to_owned());
    }
    if !valid_name(name) {
        return Err("A theme stylesheet name must be a plain .css file name.".to_owned());
    }
    let directory = themes_dir(ctx);
    let path = directory.join(name);
    let directory_metadata = fs::symlink_metadata(&directory)
        .map_err(|_| "The themes folder does not exist yet.".to_owned())?;
    if !directory_metadata.file_type().is_dir() {
        return Err("The themes folder must be a regular directory.".to_owned());
    }
    let canonical_dir = directory
        .canonicalize()
        .map_err(|_| "The themes folder does not exist yet.".to_owned())?;
    let canonical = path
        .canonicalize()
        .map_err(|_| format!("The theme stylesheet {name} does not exist."))?;
    if !canonical.starts_with(&canonical_dir) {
        return Err("The theme stylesheet must stay inside the themes folder.".to_owned());
    }
    let mut options = fs::OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        // O_NONBLOCK keeps a FIFO from blocking the read; the type check below
        // then rejects anything that is not a regular file.
        options.custom_flags(libc::O_NONBLOCK);
    }
    let file = options
        .open(&canonical)
        .map_err(|error| format!("The theme stylesheet {name} could not be opened: {error}"))?;
    let metadata = file
        .metadata()
        .map_err(|error| format!("The theme stylesheet {name} could not be inspected: {error}"))?;
    if !metadata.is_file() {
        return Err("The theme stylesheet is not a regular file.".to_owned());
    }
    if metadata.len() > MAX_BYTES {
        return Err("The theme stylesheet is larger than 256 KB.".to_owned());
    }
    let mut css = String::new();
    file.take(MAX_BYTES + 1)
        .read_to_string(&mut css)
        .map_err(|error| format!("The theme stylesheet {name} is not valid UTF-8: {error}"))?;
    if css.len() as u64 > MAX_BYTES {
        return Err("The theme stylesheet is larger than 256 KB.".to_owned());
    }
    Ok(css)
}

fn list(ctx: &crate::Context) -> Value {
    let directory = themes_dir(ctx);
    let mut themes = Vec::new();
    if !disabled()
        && fs::symlink_metadata(&directory).is_ok_and(|metadata| metadata.file_type().is_dir())
    {
        if let Ok(entries) = fs::read_dir(&directory) {
            for entry in entries.flatten() {
                let name = entry.file_name();
                let Some(name) = name.to_str() else { continue };
                if !valid_name(name) {
                    continue;
                }
                // Do not offer a symlink that `read_stylesheet` would reject.
                let path = entry.path();
                let Ok(metadata) = fs::symlink_metadata(&path) else {
                    continue;
                };
                if metadata.file_type().is_file() {
                    themes.push(name.to_owned());
                }
            }
        }
    }
    themes.sort();
    json!({
        "directory": directory.to_string_lossy(),
        "themes": themes,
        "disabled": disabled(),
        "max_bytes": MAX_BYTES,
    })
}

fn template(ctx: &crate::Context) -> crate::AppResult<Value> {
    if disabled() {
        return Err("Custom stylesheets are disabled in this environment.".to_owned());
    }
    let directory = themes_dir(ctx);
    fs::create_dir_all(&directory)
        .map_err(|error| format!("The themes folder could not be created: {error}"))?;
    let directory_metadata = fs::symlink_metadata(&directory)
        .map_err(|error| format!("The themes folder could not be inspected: {error}"))?;
    if !directory_metadata.file_type().is_dir() {
        return Err("The themes folder must be a regular directory.".to_owned());
    }
    let path = directory.join(TEMPLATE_NAME);
    // `exists()` follows a dangling symlink and reports false; `symlink_metadata`
    // sees it, so the template never writes through a link planted in the folder.
    let created = if fs::symlink_metadata(&path).is_ok() {
        false
    } else {
        fs::write(&path, TEMPLATE)
            .map_err(|error| format!("The custom stylesheet could not be created: {error}"))?;
        true
    };
    Ok(json!({
        "file": TEMPLATE_NAME,
        "path": path.to_string_lossy(),
        "created": created,
    }))
}

pub fn dispatch(ctx: &crate::Context, action: &str, args: Value) -> crate::AppResult<Value> {
    match action {
        "list" => Ok(list(ctx)),
        "read" => {
            let name = args
                .get("file")
                .and_then(Value::as_str)
                .ok_or_else(|| "appearance.read needs a file name".to_owned())?;
            Ok(json!({"file": name, "css": read_stylesheet(ctx, name)?}))
        }
        "template" => template(ctx),
        _ => Err(format!("Unknown appearance action: {action}")),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn context(root: &Path) -> crate::Context {
        crate::Context::with_paths(crate::Paths {
            home: root.to_path_buf(),
            config_dir: root.join("config"),
            data_dir: root.join("data"),
        })
        .unwrap()
    }

    #[test]
    fn names_cannot_leave_the_themes_folder() {
        for name in [
            "",
            "../x.css",
            "a/b.css",
            "a\\b.css",
            ".hidden.css",
            "x.txt",
            "x.css/",
        ] {
            assert!(!valid_name(name), "{name:?} must be rejected");
        }
        assert!(valid_name("custom.css"));
        assert!(valid_name("my theme.css"));
    }

    #[test]
    fn the_template_is_written_once_and_can_be_read_back() {
        let temp = tempfile::tempdir().unwrap();
        let ctx = context(temp.path());
        let first = template(&ctx).unwrap();
        assert_eq!(first["created"], true);
        let second = template(&ctx).unwrap();
        assert_eq!(second["created"], false);
        let css = read_stylesheet(&ctx, TEMPLATE_NAME).unwrap();
        assert!(css.contains("semi-stable interface"));
        assert_eq!(list(&ctx)["themes"], json!([TEMPLATE_NAME]));
    }

    #[test]
    fn a_stylesheet_outside_the_folder_is_refused() {
        let temp = tempfile::tempdir().unwrap();
        let ctx = context(temp.path());
        fs::create_dir_all(themes_dir(&ctx)).unwrap();
        let outside = temp.path().join("outside.css");
        fs::write(&outside, "body{}").unwrap();
        let link = themes_dir(&ctx).join("link.css");
        #[cfg(unix)]
        std::os::unix::fs::symlink(&outside, &link).unwrap();
        #[cfg(unix)]
        assert!(read_stylesheet(&ctx, "link.css").is_err());
    }

    #[cfg(unix)]
    #[test]
    fn the_template_never_writes_through_a_dangling_symlink() {
        let temp = tempfile::tempdir().unwrap();
        let ctx = context(temp.path());
        fs::create_dir_all(themes_dir(&ctx)).unwrap();
        let outside = temp.path().join("outside.css");
        let link = themes_dir(&ctx).join(TEMPLATE_NAME);
        #[cfg(unix)]
        std::os::unix::fs::symlink(&outside, &link).unwrap();
        let result = template(&ctx).unwrap();
        assert_eq!(result["created"], false);
        #[cfg(unix)]
        assert!(!outside.exists(), "the template must not create its target");
    }

    #[test]
    fn a_css_named_pipe_is_rejected_instead_of_blocking() {
        let temp = tempfile::tempdir().unwrap();
        let ctx = context(temp.path());
        fs::create_dir_all(themes_dir(&ctx)).unwrap();
        #[cfg(unix)]
        {
            let fifo = themes_dir(&ctx).join("pipe.css");
            let name = std::ffi::CString::new(fifo.to_string_lossy().as_bytes()).unwrap();
            // SAFETY: the path is a valid NUL-terminated C string in a temp dir.
            assert_eq!(unsafe { libc::mkfifo(name.as_ptr(), 0o600) }, 0);
            let error = read_stylesheet(&ctx, "pipe.css").unwrap_err();
            assert!(error.contains("regular file"), "{error}");
        }
    }
}
