//! Remembers the main window's size and maximized state between starts.
//!
//! Only the size of the normal (not maximized) window and the maximized flag
//! are stored. The position is not: Wayland does not let a client place its
//! own window, and on X11 the window manager's placement is a fine default.

#[cfg(target_os = "linux")]
use gtk::prelude::GtkWindowExt;
use linux_defender_core::common::atomic_write;
use serde::{Deserialize, Serialize};
use std::{fs, io::ErrorKind, path::Path, sync::Mutex};

const FILE_NAME: &str = "window_state.json";
/// Size of a first start, in logical pixels. This restores the original
/// comfortable desktop window: the full sidebar and page remain readable
/// without the extra width that made the default feel oversized.
pub(crate) const DEFAULT_SIZE: (f64, f64) = (900.0, 700.0);
/// Largest former default window. Saved sizes at or below this are migrated
/// once to the restored default; larger custom windows are preserved.
const LEGACY_MIGRATION_MAX: (f64, f64) = (1120.0, 760.0);
/// Upper bound for a stored side, so a corrupt file cannot request a huge surface.
const MAX_SIDE: f64 = 16_384.0;
/// Current state format. Revision 3 marks that the saved size has been
/// reviewed against the restored default window; older files are migrated once
/// when they do not already exceed the largest former default.
const STATE_REVISION: u32 = 3;

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub(crate) struct WindowState {
    /// Width of the normal window in logical pixels.
    pub(crate) width: f64,
    /// Height of the normal window in logical pixels.
    pub(crate) height: f64,
    #[serde(default)]
    pub(crate) maximized: bool,
}

#[derive(Deserialize)]
struct StoredWindowState {
    width: f64,
    height: f64,
    #[serde(default)]
    maximized: bool,
    #[serde(default)]
    revision: u32,
}

#[derive(Serialize)]
struct SavedWindowState {
    width: f64,
    height: f64,
    maximized: bool,
    revision: u32,
}

impl Default for WindowState {
    fn default() -> Self {
        Self {
            width: DEFAULT_SIZE.0,
            height: DEFAULT_SIZE.1,
            maximized: false,
        }
    }
}

impl WindowState {
    /// Keeps a stored size within the supported range; `None` when it is not a
    /// usable size at all.
    fn sanitized(self, min: (f64, f64)) -> Option<Self> {
        let side = |value: f64, min: f64| {
            (value.is_finite() && value > 0.0).then(|| value.round().clamp(min, MAX_SIDE))
        };
        Some(Self {
            width: side(self.width, min.0)?,
            height: side(self.height, min.1)?,
            maximized: self.maximized,
        })
    }
}

/// Reads the stored state from `dir`. A missing, unreadable or invalid file
/// gives the default state, so the window always opens.
pub(crate) fn load(dir: &Path, min: (f64, f64)) -> Result<WindowState, String> {
    let path = dir.join(FILE_NAME);
    let bytes = match fs::read(&path) {
        Ok(bytes) => bytes,
        Err(error) if error.kind() == ErrorKind::NotFound => return Ok(WindowState::default()),
        Err(error) => return Err(format!("failed to read the window state: {error}")),
    };
    let stored = serde_json::from_slice::<StoredWindowState>(&bytes)
        .map_err(|_| "the stored window state is invalid".to_owned())?;
    let state = WindowState {
        width: stored.width,
        height: stored.height,
        maximized: stored.maximized,
    }
    .sanitized(min)
    .ok_or_else(|| "the stored window state is invalid".to_owned())?;
    if stored.revision < STATE_REVISION
        && state.width <= LEGACY_MIGRATION_MAX.0
        && state.height <= LEGACY_MIGRATION_MAX.1
    {
        return Ok(WindowState {
            width: DEFAULT_SIZE.0,
            height: DEFAULT_SIZE.1,
            maximized: state.maximized,
        });
    }
    Ok(state)
}

fn save(dir: &Path, state: &WindowState) -> Result<(), String> {
    let bytes = serde_json::to_vec_pretty(&SavedWindowState {
        width: state.width,
        height: state.height,
        maximized: state.maximized,
        revision: STATE_REVISION,
    })
    .map_err(|error| error.to_string())?;
    atomic_write(&dir.join(FILE_NAME), &bytes, 0o600)
}

/// The window size to restore later, in logical pixels.
///
/// On Linux this is GTK's own window size, which is what a new window is
/// created with. The size in resize events can include client-side shadows
/// and title bar on Wayland, which would grow the window on every start.
pub(crate) fn restorable_size(
    window: &tauri::Window,
    size: tauri::PhysicalSize<u32>,
) -> Option<(f64, f64)> {
    #[cfg(target_os = "linux")]
    if let Ok(gtk_window) = window.gtk_window() {
        let (width, height) = gtk_window.size();
        return Some((f64::from(width), f64::from(height)));
    }
    let size = size.to_logical::<f64>(window.scale_factor().ok()?);
    Some((size.width, size.height))
}

/// Follows the window's size and maximized state as it changes, so the state
/// can be written when the window hides or the app exits, even after the
/// window itself is gone.
pub(crate) struct Tracker {
    tracked: Mutex<Tracked>,
    /// Orders writes, so an older state is never stored over a newer one.
    /// Held only while saving, never by the UI thread's [`Tracker::observe`].
    writing: Mutex<()>,
}

struct Tracked {
    state: WindowState,
    /// Counts changes; `saved` is the change last written.
    changes: u64,
    saved: u64,
}

impl Tracker {
    /// `unsaved` marks a state that must be written even without changes,
    /// such as the default that replaces an invalid file.
    pub(crate) fn new(state: WindowState, unsaved: bool) -> Self {
        Self {
            tracked: Mutex::new(Tracked {
                state,
                changes: u64::from(unsaved),
                saved: 0,
            }),
            writing: Mutex::new(()),
        }
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, Tracked> {
        self.tracked
            .lock()
            .unwrap_or_else(|poison| poison.into_inner())
    }

    /// Records a new window size in logical pixels. A maximized window keeps
    /// the last normal size, which is what unmaximizing returns to.
    pub(crate) fn observe(&self, size: (f64, f64), maximized: bool) {
        let mut tracked = self.lock();
        let mut next = tracked.state;
        next.maximized = maximized;
        if !maximized && size.0.is_finite() && size.1.is_finite() && size.0 > 0.0 && size.1 > 0.0 {
            next.width = size.0.round();
            next.height = size.1.round();
        }
        if next != tracked.state {
            tracked.state = next;
            tracked.changes += 1;
        }
    }

    /// The state to write, if it changed since it was last saved.
    #[cfg(test)]
    fn changed(&self) -> Option<WindowState> {
        let tracked = self.lock();
        (tracked.changes != tracked.saved).then_some(tracked.state)
    }

    /// Writes the state to `dir` if it changed since the last save.
    pub(crate) fn save_if_changed(&self, dir: &Path) -> Result<(), String> {
        let _writing = self
            .writing
            .lock()
            .unwrap_or_else(|poison| poison.into_inner());
        let (state, change) = {
            let tracked = self.lock();
            if tracked.changes == tracked.saved {
                return Ok(());
            }
            (tracked.state, tracked.changes)
        };
        save(dir, &state)?;
        let mut tracked = self.lock();
        tracked.saved = tracked.saved.max(change);
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::TempDir;

    const MIN: (f64, f64) = (360.0, 480.0);

    #[test]
    fn a_first_start_uses_the_default_size() {
        let temp = TempDir::new().unwrap();
        assert_eq!(load(temp.path(), MIN).unwrap(), WindowState::default());
    }

    #[test]
    fn a_first_start_opens_the_restored_comfortable_desktop_window() {
        assert_eq!(DEFAULT_SIZE, (900.0, 700.0));
        assert!(
            DEFAULT_SIZE.0 >= 900.0,
            "default width must fit the sidebar and a comfortable content column"
        );
        assert!(
            DEFAULT_SIZE.1 >= 700.0,
            "default height must clear the page header and overview"
        );
    }

    #[test]
    fn a_saved_state_is_restored() {
        let temp = TempDir::new().unwrap();
        let state = WindowState {
            width: 1280.0,
            height: 860.0,
            maximized: true,
        };
        save(temp.path(), &state).unwrap();
        assert_eq!(load(temp.path(), MIN).unwrap(), state);
    }

    #[test]
    fn a_legacy_default_or_narrow_window_is_migrated() {
        let temp = TempDir::new().unwrap();
        for (size, revision) in [
            ((900.0, 700.0), 0),
            ((1046.0, 700.0), 0),
            ((1084.0, 700.0), 2),
            ((1120.0, 760.0), 0),
        ] {
            fs::write(
                temp.path().join(FILE_NAME),
                format!(
                    r#"{{"width": {}, "height": {}, "maximized": false, "revision": {}}}"#,
                    size.0, size.1, revision
                ),
            )
            .unwrap();
            assert_eq!(load(temp.path(), MIN).unwrap(), WindowState::default());
        }
        fs::write(
            temp.path().join(FILE_NAME),
            r#"{"width": 900, "height": 700, "maximized": true, "revision": 2}"#,
        )
        .unwrap();
        assert_eq!(
            load(temp.path(), MIN).unwrap(),
            WindowState {
                width: DEFAULT_SIZE.0,
                height: DEFAULT_SIZE.1,
                maximized: true,
            }
        );
    }

    #[test]
    fn a_legacy_size_larger_in_one_dimension_is_preserved() {
        let temp = TempDir::new().unwrap();
        fs::write(
            temp.path().join(FILE_NAME),
            r#"{"width": 1200, "height": 700, "maximized": false, "revision": 2}"#,
        )
        .unwrap();
        assert_eq!(
            load(temp.path(), MIN).unwrap(),
            WindowState {
                width: 1200.0,
                height: 700.0,
                maximized: false,
            }
        );
    }

    #[test]
    fn a_legacy_larger_custom_size_is_preserved() {
        let temp = TempDir::new().unwrap();
        fs::write(
            temp.path().join(FILE_NAME),
            r#"{"width": 1280, "height": 860, "maximized": false}"#,
        )
        .unwrap();
        assert_eq!(
            load(temp.path(), MIN).unwrap(),
            WindowState {
                width: 1280.0,
                height: 860.0,
                maximized: false,
            }
        );
    }

    #[test]
    fn a_current_revision_small_size_is_restored() {
        let temp = TempDir::new().unwrap();
        let state = WindowState {
            width: 640.0,
            height: 560.0,
            maximized: false,
        };
        save(temp.path(), &state).unwrap();
        assert_eq!(load(temp.path(), MIN).unwrap(), state);
    }

    #[test]
    fn stored_sizes_are_kept_within_bounds() {
        let temp = TempDir::new().unwrap();
        fs::write(
            temp.path().join(FILE_NAME),
            r#"{"width": 100, "height": 99999}"#,
        )
        .unwrap();
        assert_eq!(
            load(temp.path(), MIN).unwrap(),
            WindowState {
                width: MIN.0,
                height: MAX_SIDE,
                maximized: false,
            }
        );
    }

    #[test]
    fn an_invalid_file_is_reported() {
        let temp = TempDir::new().unwrap();
        for content in [
            "not json",
            r#"{"width": -1, "height": 700}"#,
            r#"{"width": 800}"#,
        ] {
            fs::write(temp.path().join(FILE_NAME), content).unwrap();
            assert!(load(temp.path(), MIN).is_err(), "{content}");
        }
    }

    #[test]
    fn maximizing_keeps_the_normal_size() {
        let tracker = Tracker::new(WindowState::default(), false);
        tracker.observe((1200.0, 800.0), false);
        tracker.observe((2560.0, 1400.0), true);
        assert_eq!(
            tracker.changed(),
            Some(WindowState {
                width: 1200.0,
                height: 800.0,
                maximized: true,
            })
        );
        tracker.observe((1200.0, 800.0), false);
        assert_eq!(tracker.changed().map(|state| state.maximized), Some(false));
    }

    #[test]
    fn only_a_changed_state_is_written() {
        let temp = TempDir::new().unwrap();
        let tracker = Tracker::new(WindowState::default(), false);
        tracker.save_if_changed(temp.path()).unwrap();
        assert!(!temp.path().join(FILE_NAME).exists());
        tracker.observe((1000.0, 750.0), false);
        tracker.save_if_changed(temp.path()).unwrap();
        assert_eq!(tracker.changed(), None);
        assert_eq!(
            load(temp.path(), MIN).unwrap(),
            WindowState {
                width: 1000.0,
                height: 750.0,
                maximized: false,
            }
        );
    }

    #[test]
    fn a_state_replacing_an_invalid_file_is_written() {
        let temp = TempDir::new().unwrap();
        fs::write(temp.path().join(FILE_NAME), "not json").unwrap();
        let tracker = Tracker::new(WindowState::default(), true);
        tracker.save_if_changed(temp.path()).unwrap();
        assert_eq!(load(temp.path(), MIN).unwrap(), WindowState::default());
    }

    #[test]
    fn an_unchanged_window_is_not_written() {
        let tracker = Tracker::new(WindowState::default(), false);
        tracker.observe(DEFAULT_SIZE, false);
        assert_eq!(tracker.changed(), None);
    }
}
