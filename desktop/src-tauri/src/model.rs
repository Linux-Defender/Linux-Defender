use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Default, Serialize)]
pub struct StartupState {
    pub paths: Vec<String>,
    pub virustotal: bool,
    pub tray_available: bool,
    pub version: String,
    pub system_titlebar: bool,
    /// Saved appearance choice. The renderer applies it before the first
    /// paint, so a dark or high-contrast theme never flashes the light default.
    pub appearance_theme: String,
    /// Whether the renderer follows the desktop accent. False keeps the
    /// Guardian green so the app and site share one palette.
    pub appearance_system_accent: bool,
    pub debug_log: String,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub active_jobs: Vec<String>,
    /// The operation id of an active scanner.scan, if one survived a WebView
    /// reload. active_jobs also exposes internal job labels, which are not
    /// valid scanner.cancel ids.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub active_scan_id: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub accent: Option<String>,
}

#[derive(Debug, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct ChoosePathsOptions {
    pub title: Option<String>,
    pub multiple: Option<bool>,
    pub directory: Option<bool>,
    pub filters: Option<Vec<FileFilter>>,
    /// Native-side purpose tag. `config` grants the exact selected `.conf`
    /// file only for configuration operations instead of every file action.
    pub purpose: Option<String>,
    /// Upstream-compatible config-picker flag. Equivalent to `purpose: "config"`
    /// and always selects a single file under the config dialog title.
    pub clamav_config: Option<bool>,
}

#[derive(Debug, Deserialize)]
pub struct FileFilter {
    pub name: String,
    pub extensions: Vec<String>,
}

#[derive(Debug, Serialize)]
pub struct ChosenPaths {
    pub paths: Vec<String>,
}

#[derive(Debug, Serialize)]
pub struct SavedExport {
    pub saved: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub path: Option<String>,
}

#[derive(Debug, Serialize)]
pub struct CloseResult {
    pub action: String,
}
