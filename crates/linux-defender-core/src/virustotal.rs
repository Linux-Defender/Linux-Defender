use crate::credentials::{Account, CredentialStore};
use crate::net::{desktop_route, environment_proxy_configured, ProxyLookupError, ProxyRoute};
use crate::{
    common::{path_from_wire, path_to_wire, sha256_hex},
    AppResult, Context,
};
use reqwest::blocking::{multipart, Client};
use reqwest::header::HeaderValue;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, HashMap};
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Seek, SeekFrom};
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicU8, Ordering};
use std::sync::{Arc, Condvar, Mutex};
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use url::Url;
use walkdir::WalkDir;

pub const VT_API_BASE: &str = "https://www.virustotal.com/api/v3";
/// The only origin that may receive API-keyed or upload requests.
const VT_ORIGIN: &str = "https://www.virustotal.com";
/// Path prefix of the one-time large-file upload URLs.
const VT_UPLOAD_PATH_PREFIX: &str = "/_ah/upload/";
pub const VT_MAX_FILE_SIZE: u64 = 650 * 1024 * 1024;
pub const VT_FOLDER_MAX_FILES: usize = 100;
pub const VT_FOLDER_MAX_BYTES: u64 = 1024 * 1024 * 1024;
pub const VT_FOLDER_MAX_ENTRIES: usize = 10_000;
pub const VT_DIRECT_UPLOAD_MAX: u64 = 32 * 1024 * 1024;
pub const VT_RATE_LIMIT_REQUESTS: usize = 4;
pub const VT_RATE_LIMIT_WINDOW: Duration = Duration::from_secs(60);
pub const VT_DAILY_RATE_LIMIT_REQUESTS: usize = 500;
pub const VT_DAILY_RATE_LIMIT_WINDOW: Duration = Duration::from_secs(24 * 60 * 60);
pub const VT_REQUEST_TIMEOUT: Duration = Duration::from_secs(30);
pub const VT_UPLOAD_TIMEOUT: Duration = Duration::from_secs(300);
pub const VT_MAX_RETRIES: usize = 3;
const VT_RETRY_BASE_DELAY: Duration = Duration::from_secs(2);
const ANALYSIS_POLL_INTERVAL: Duration = Duration::from_secs(5);
const ANALYSIS_MAX_WAIT: Duration = Duration::from_secs(120);
/// Requests of the last 24 hours, shared by every Linux Defender process of the user.
const DAILY_QUOTA_FILE: &str = "virustotal-quota.json";
const DAILY_QUOTA_LOCK_FILE: &str = "virustotal-quota.lock";
/// Marks a minute slot as booked but not yet sent: it lies in the future, so it
/// cannot expire while the daily count waits for another process.
const PENDING_SLOT_HOLD: Duration = Duration::from_secs(24 * 60 * 60);
pub const DAILY_LIMIT_REACHED: &str =
    "Daily VirusTotal request limit reached. Try again later or raise the limit in Preferences.";
const CONNECTION_FAILED: &str = "Could not connect to VirusTotal. If your network requires a proxy, set it in the system proxy settings or in HTTPS_PROXY.";
const PROXY_UNSUPPORTED: &str = "The system proxy settings only offer a SOCKS proxy, which VirusTotal lookups cannot use. Configure an HTTP proxy or set HTTPS_PROXY.";
/// Upper bound for asking the desktop which proxy to use (PAC scripts, the portal).
const PROXY_LOOKUP_TIMEOUT: Duration = Duration::from_secs(10);

/// Scheme, host and port of `url`, with the default port left out.
fn url_origin(raw: &str) -> Option<String> {
    let origin = Url::parse(raw).ok()?.origin();
    origin.is_tuple().then(|| origin.ascii_serialization())
}

/// Keyed VirusTotal requests must target the exact official API origin. The
/// API key is never attached to subdomains, custom ports, userinfo URLs, or
/// paths outside `/api/v3/`.
fn is_official_api_url(raw: &str) -> bool {
    let Ok(url) = Url::parse(raw) else {
        return false;
    };
    let path = url.path();
    url.scheme() == "https"
        && url.host_str() == Some("www.virustotal.com")
        && url.port().is_none()
        && url.username().is_empty()
        && url.password().is_none()
        && path.starts_with("/api/v3/")
        && path.len() > "/api/v3/".len()
}

/// Large-file upload URLs returned by VirusTotal are pre-signed and must stay
/// on VirusTotal's official HTTPS origin and upload path, with no credentials,
/// query or fragment. The explicit test constructor allows same-origin HTTP
/// fakes without weakening production clients.
fn is_allowed_upload_url(raw: &str, base_url: &str, allow_test_urls: bool) -> bool {
    let Ok(url) = Url::parse(raw) else {
        return false;
    };
    if !url.username().is_empty()
        || url.password().is_some()
        || url.query().is_some()
        || url.fragment().is_some()
    {
        return false;
    }
    if !url.path().starts_with(VT_UPLOAD_PATH_PREFIX)
        || url.path().len() <= VT_UPLOAD_PATH_PREFIX.len()
    {
        return false;
    }
    if allow_test_urls {
        let Ok(base) = Url::parse(base_url) else {
            return false;
        };
        return url.scheme() == base.scheme()
            && url.host_str() == base.host_str()
            && url.port_or_known_default() == base.port_or_known_default();
    }
    url.scheme() == "https" && url.host_str() == Some("www.virustotal.com") && url.port().is_none()
}

/// Local request budget for the VirusTotal API. The defaults match the free
/// tier; zero turns a limit off and leaves throttling to VirusTotal's HTTP 429.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct VtRateLimits {
    pub per_minute: usize,
    pub per_day: usize,
}

impl VtRateLimits {
    pub const FREE_TIER: Self = Self {
        per_minute: VT_RATE_LIMIT_REQUESTS,
        per_day: VT_DAILY_RATE_LIMIT_REQUESTS,
    };

    pub fn from_settings(settings: &Value) -> Self {
        let (per_minute, per_day) = crate::settings::virustotal_rate_limits(settings);
        Self {
            per_minute: usize::try_from(per_minute).unwrap_or(VT_RATE_LIMIT_REQUESTS),
            per_day: usize::try_from(per_day).unwrap_or(VT_DAILY_RATE_LIMIT_REQUESTS),
        }
    }
}

impl Default for VtRateLimits {
    fn default() -> Self {
        Self::FREE_TIER
    }
}

struct RateLimiter {
    history: Mutex<RateLimitHistory>,
}

#[derive(Default)]
struct RateLimitHistory {
    minute_requests: Vec<Instant>,
    daily_requests: Vec<Instant>,
}

impl RateLimiter {
    fn new() -> Self {
        Self {
            history: Mutex::new(RateLimitHistory::default()),
        }
    }
}

struct VtRateState {
    limiter: Arc<RateLimiter>,
}

impl VtRateState {
    fn new() -> Self {
        Self {
            limiter: Arc::new(RateLimiter::new()),
        }
    }
}

static GENERATED_ID: AtomicU64 = AtomicU64::new(0);
pub type ProgressCallback = Arc<dyn Fn(VTProgress) + Send + Sync>;

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct VTProgress {
    pub stage: &'static str,
    pub bytes_sent: u64,
    pub bytes_total: u64,
    pub analysis_url: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct VTFolderFile {
    pub path: String,
    pub size: u64,
    pub identity: FileIdentity,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct VTFolderPreview {
    pub folder_path: String,
    pub files: Vec<VTFolderFile>,
    pub total_bytes: u64,
    pub skipped_entries: u64,
}

pub fn preview_folder(raw_path: &str) -> AppResult<VTFolderPreview> {
    let folder = path_from_wire(raw_path)?;
    let root_metadata = fs::symlink_metadata(&folder).map_err(|_| "Cannot read selected folder")?;
    if !root_metadata.is_dir() || root_metadata.file_type().is_symlink() {
        return Err("Select a real folder, not a symbolic link".into());
    }
    let mut files = Vec::new();
    let mut total_bytes = 0u64;
    let mut skipped_entries = 0u64;
    for (visited, entry) in WalkDir::new(&folder)
        .follow_links(false)
        .max_open(32)
        .into_iter()
        .enumerate()
    {
        if visited >= VT_FOLDER_MAX_ENTRIES {
            return Err(format!(
                "Folder exceeds the {VT_FOLDER_MAX_ENTRIES} entry VirusTotal preview limit"
            ));
        }
        let entry = match entry {
            Ok(entry) => entry,
            Err(_) => {
                skipped_entries += 1;
                continue;
            }
        };
        if entry.depth() == 0 {
            continue;
        }
        if entry.file_type().is_symlink() {
            skipped_entries += 1;
            continue;
        }
        if !entry.file_type().is_file() {
            continue;
        }
        let pinned = match PinnedFile::open(entry.path()) {
            Ok(file) => file,
            Err(_) => {
                skipped_entries += 1;
                continue;
            }
        };
        let size = pinned.identity.size;
        if size > VT_MAX_FILE_SIZE {
            return Err(
                "Folder contains a file larger than the 650 MiB VirusTotal file limit".into(),
            );
        }
        if files.len() >= VT_FOLDER_MAX_FILES {
            return Err(format!(
                "Folder exceeds the {VT_FOLDER_MAX_FILES} file VirusTotal limit"
            ));
        }
        total_bytes = total_bytes
            .checked_add(size)
            .ok_or("Folder size is too large")?;
        if total_bytes > VT_FOLDER_MAX_BYTES {
            return Err("Folder exceeds the 1 GiB VirusTotal upload limit".into());
        }
        files.push(VTFolderFile {
            path: path_to_wire(entry.path()),
            size,
            identity: pinned.identity,
        });
    }
    files.sort_by(|left, right| left.path.cmp(&right.path));
    Ok(VTFolderPreview {
        folder_path: path_to_wire(&folder),
        files,
        total_bytes,
        skipped_entries,
    })
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum VTScanStatus {
    Clean,
    Detected,
    Error,
    Pending,
    RateLimited,
    NotFound,
    FileTooLarge,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct VTDetection {
    pub engine_name: String,
    pub category: String,
    pub result: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct VTScanResult {
    pub status: VTScanStatus,
    pub file_path: String,
    pub sha256: String,
    pub detections: u64,
    pub total_engines: u64,
    pub detection_details: Vec<VTDetection>,
    pub scan_date: Option<String>,
    pub permalink: Option<String>,
    pub error_message: Option<String>,
    pub duration: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct VTUrlScanResult {
    pub status: VTScanStatus,
    pub url: String,
    pub sha256: String,
    pub analysis_id: Option<String>,
    pub detections: u64,
    pub total_engines: u64,
    pub detection_details: Vec<VTDetection>,
    pub analysis_url: Option<String>,
    pub error_message: Option<String>,
    pub duration: f64,
}

impl VTUrlScanResult {
    fn error(url: &str, message: &'static str) -> Self {
        let trimmed = url.trim();
        let normalized = validate_scan_url(trimmed).ok();
        Self {
            status: VTScanStatus::Error,
            url: url.to_owned(),
            sha256: if trimmed.is_empty() {
                String::new()
            } else {
                sha256_hex(normalized.as_deref().unwrap_or(trimmed))
            },
            analysis_id: None,
            detections: 0,
            total_engines: 0,
            detection_details: Vec::new(),
            analysis_url: None,
            error_message: Some(message.to_owned()),
            duration: 0.0,
        }
    }
}

impl VTScanResult {
    fn empty(
        status: VTScanStatus,
        file_path: impl Into<String>,
        sha256: impl Into<String>,
    ) -> Self {
        let sha256 = sha256.into();
        let permalink = (sha256.len() == 64 && sha256.bytes().all(|byte| byte.is_ascii_hexdigit()))
            .then(|| format!("https://www.virustotal.com/gui/file/{sha256}"));
        Self {
            status,
            file_path: file_path.into(),
            sha256,
            detections: 0,
            total_engines: 0,
            detection_details: Vec::new(),
            scan_date: None,
            permalink,
            error_message: None,
            duration: 0.0,
        }
    }

    pub fn is_clean(&self) -> bool {
        matches!(self.status, VTScanStatus::Clean | VTScanStatus::NotFound)
    }

    pub fn has_threats(&self) -> bool {
        self.status == VTScanStatus::Detected
    }

    pub fn is_error(&self) -> bool {
        matches!(
            self.status,
            VTScanStatus::Error | VTScanStatus::RateLimited | VTScanStatus::FileTooLarge
        )
    }

    fn error(
        file_path: impl Into<String>,
        sha256: impl Into<String>,
        message: &'static str,
    ) -> Self {
        let mut result = Self::empty(VTScanStatus::Error, file_path, sha256);
        result.error_message = Some(message.into());
        result
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum HttpMethod {
    Get,
    Post,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct FileIdentity {
    device: u64,
    inode: u64,
    size: u64,
    modified_seconds: i64,
    modified_nanoseconds: i64,
    changed_seconds: i64,
    changed_nanoseconds: i64,
}

impl FileIdentity {
    fn from_file(file: &File) -> Result<Self, TransportError> {
        let metadata = file.metadata().map_err(|_| TransportError::Other)?;
        if !metadata.file_type().is_file() {
            return Err(TransportError::Other);
        }
        Ok(Self {
            device: metadata.dev(),
            inode: metadata.ino(),
            size: metadata.len(),
            modified_seconds: metadata.mtime(),
            modified_nanoseconds: metadata.mtime_nsec(),
            changed_seconds: metadata.ctime(),
            changed_nanoseconds: metadata.ctime_nsec(),
        })
    }
}

#[derive(Debug, Clone)]
struct PinnedFile {
    file: Arc<Mutex<File>>,
    identity: FileIdentity,
    path: PathBuf,
    filename: String,
    follow_symlink: bool,
}

impl PinnedFile {
    fn open(path: &Path) -> Result<Self, &'static str> {
        Self::open_with_follow(path, false)
    }

    fn open_with_follow(path: &Path, follow_symlink: bool) -> Result<Self, &'static str> {
        // Only the automatic check follows a symlink, and only when the active
        // scan profile explicitly opted in. Manual scans stay nofollow.
        let flags =
            libc::O_CLOEXEC | libc::O_NONBLOCK | if follow_symlink { 0 } else { libc::O_NOFOLLOW };
        let file = OpenOptions::new()
            .read(true)
            .custom_flags(flags)
            .open(path)
            .map_err(|error| {
                if error.kind() == std::io::ErrorKind::NotFound {
                    "File not found"
                } else {
                    "Cannot access file"
                }
            })?;
        let identity = FileIdentity::from_file(&file).map_err(|_| "Path is not a regular file")?;
        let filename = path
            .file_name()
            .and_then(|name| name.to_str())
            .unwrap_or("file")
            .to_owned();
        Ok(Self {
            file: Arc::new(Mutex::new(file)),
            identity,
            path: path.to_owned(),
            filename,
            follow_symlink,
        })
    }

    fn path_unchanged(&self) -> bool {
        let flags = libc::O_CLOEXEC
            | libc::O_NONBLOCK
            | if self.follow_symlink {
                0
            } else {
                libc::O_NOFOLLOW
            };
        OpenOptions::new()
            .read(true)
            .custom_flags(flags)
            .open(&self.path)
            .ok()
            .and_then(|file| FileIdentity::from_file(&file).ok())
            .is_some_and(|identity| identity == self.identity)
    }

    fn unchanged(&self) -> bool {
        self.file
            .lock()
            .ok()
            .and_then(|file| FileIdentity::from_file(&file).ok())
            .is_some_and(|identity| identity == self.identity)
            && self.path_unchanged()
    }

    fn calculate_sha256(
        &self,
        cancelled: &std::sync::atomic::AtomicBool,
        progress: Option<&ProgressCallback>,
    ) -> AppResult<String> {
        let mut file = self
            .file
            .lock()
            .map_err(|_| "Cannot read file".to_owned())?;
        file.seek(SeekFrom::Start(0))
            .map_err(|_| "Cannot read file".to_owned())?;
        let mut digest = Sha256::new();
        let mut buffer = [0u8; 64 * 1024];
        let mut bytes_read = 0u64;
        let mut last_reported = 0u64;
        loop {
            if cancelled.load(Ordering::Relaxed) {
                return Err("Scan cancelled".into());
            }
            let count = file.read(&mut buffer).map_err(|_| "Cannot read file")?;
            if count == 0 {
                break;
            }
            bytes_read += count as u64;
            digest.update(&buffer[..count]);
            if bytes_read - last_reported >= 1024 * 1024 || bytes_read == self.identity.size {
                if let Some(progress) = progress {
                    progress(VTProgress {
                        stage: "hashing",
                        bytes_sent: bytes_read,
                        bytes_total: self.identity.size,
                        analysis_url: None,
                    });
                }
                last_reported = bytes_read;
            }
        }
        Ok(hex::encode(digest.finalize()))
    }
}

#[derive(Clone)]
pub enum HttpBody {
    Empty,
    Url(String),
    File {
        file: Arc<Mutex<File>>,
        identity: FileIdentity,
        filename: String,
        length: u64,
        progress: Option<ProgressCallback>,
    },
}
#[derive(Clone)]
pub struct HttpRequest {
    pub method: HttpMethod,
    pub url: String,
    pub timeout: Duration,
    pub body: HttpBody,
    /// Never attach the API key to a third-party upload URL.
    pub include_api_key: bool,
}

struct ProgressReader {
    file: File,
    bytes_read: u64,
    last_reported: u64,
    total: u64,
    progress: Option<ProgressCallback>,
}

impl Read for ProgressReader {
    fn read(&mut self, buffer: &mut [u8]) -> std::io::Result<usize> {
        let count = self.file.read(buffer)?;
        self.bytes_read += count as u64;
        if count > 0
            && (self.bytes_read - self.last_reported >= 256 * 1024 || self.bytes_read >= self.total)
        {
            if let Some(progress) = &self.progress {
                progress(VTProgress {
                    stage: "uploading",
                    bytes_sent: self.bytes_read.min(self.total),
                    bytes_total: self.total,
                    analysis_url: None,
                });
            }
            self.last_reported = self.bytes_read;
        }
        Ok(count)
    }
}

#[derive(Debug, Clone)]
pub struct HttpResponse {
    pub status: u16,
    pub body: Vec<u8>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TransportError {
    Timeout,
    Connection,
    /// The configured proxy uses a protocol the client cannot speak.
    ProxyUnsupported,
    Other,
}

/// Kept deliberately narrow so tests can assert real HTTP protocol decisions
/// without touching a keyring or network account.
pub trait HttpTransport: Send + Sync {
    /// Settles slow work before a request, such as the proxy lookup, so the
    /// caller can check cancellation again right before anything is sent.
    fn prepare(&self, _url: &str, _limit: Duration) -> Result<(), TransportError> {
        Ok(())
    }

    fn execute(&self, request: HttpRequest) -> Result<HttpResponse, TransportError>;
}

struct ReqwestTransport {
    api_key: HeaderValue,
    /// Requests to any other scheme, host or port are refused before the proxy
    /// lookup and before the key can be attached.
    origin: String,
    /// HTTPS_PROXY or ALL_PROXY is set; reqwest then routes every request itself.
    environment_proxy: bool,
    /// Desktop proxy decision per scheme, host and port.
    routes: Mutex<HashMap<String, ProxyRoute>>,
    /// One client per route: `None` connects directly or uses the environment.
    clients: Mutex<HashMap<Option<String>, Client>>,
}

impl ReqwestTransport {
    fn new(api_key: &str) -> AppResult<Self> {
        // Secret Service and pasted input may carry surrounding whitespace;
        // HeaderValue rejects control characters such as a trailing newline.
        let api_key = HeaderValue::from_str(api_key.trim()).map_err(|_| "Invalid API key")?;
        let transport = Self {
            api_key,
            origin: VT_ORIGIN.to_owned(),
            environment_proxy: environment_proxy_configured(),
            routes: Mutex::new(HashMap::new()),
            clients: Mutex::new(HashMap::new()),
        };
        transport
            .client(None)
            .map_err(|_| "Unable to initialize VirusTotal connection")?;
        Ok(transport)
    }

    fn ensure_origin(&self, url: &str) -> Result<(), TransportError> {
        if url_origin(url).as_deref() == Some(self.origin.as_str()) {
            Ok(())
        } else {
            Err(TransportError::Other)
        }
    }

    // reqwest applies HTTPS_PROXY, ALL_PROXY and NO_PROXY itself. Without them, follow
    // the desktop proxy (GNOME settings, or the proxy portal inside Flatpak).
    // TLS still ends at VirusTotal and only trusts the bundled web roots, so a proxy
    // tunnels the API key but cannot read it.
    fn client_for(&self, url: &str, limit: Duration) -> Result<Client, TransportError> {
        if self.environment_proxy {
            return self.client(None);
        }
        let origin = reqwest::Url::parse(url)
            .map(|url| url.origin().ascii_serialization())
            .map_err(|_| TransportError::Other)?;
        let cached = self
            .routes
            .lock()
            .map_err(|_| TransportError::Other)?
            .get(&origin)
            .cloned();
        let route = match cached {
            Some(route) => route,
            None => {
                let route = desktop_route(url, limit.min(PROXY_LOOKUP_TIMEOUT)).map_err(
                    |error| match error {
                        ProxyLookupError::Connection => TransportError::Connection,
                        ProxyLookupError::Other => TransportError::Other,
                    },
                )?;
                self.routes
                    .lock()
                    .map_err(|_| TransportError::Other)?
                    .insert(origin, route.clone());
                route
            }
        };
        match route {
            ProxyRoute::Direct => self.client(None),
            ProxyRoute::Http(proxy) => self.client(Some(proxy)),
            ProxyRoute::Unsupported => Err(TransportError::ProxyUnsupported),
        }
    }

    fn client(&self, proxy: Option<String>) -> Result<Client, TransportError> {
        let mut clients = self.clients.lock().map_err(|_| TransportError::Other)?;
        if let Some(client) = clients.get(&proxy) {
            return Ok(client.clone());
        }
        // A redirect would keep the API key and skip the proxy decision for its
        // target, and VirusTotal does not redirect API calls.
        let mut builder = Client::builder()
            .use_rustls_tls()
            .redirect(reqwest::redirect::Policy::none());
        if let Some(proxy) = &proxy {
            builder = builder.proxy(reqwest::Proxy::all(proxy).map_err(|_| TransportError::Other)?);
        } else if !self.environment_proxy {
            builder = builder.no_proxy();
        }
        let client = builder.build().map_err(|_| TransportError::Other)?;
        clients.insert(proxy, client.clone());
        Ok(client)
    }
}

/// The variables reqwest reads for HTTPS requests.
fn classify_transport_error(error: reqwest::Error, method: HttpMethod) -> TransportError {
    if error.is_timeout() {
        TransportError::Timeout
    } else if error.is_connect()
        || (method == HttpMethod::Get
            && (error.is_request() || error.is_body() || error.is_decode()))
    {
        TransportError::Connection
    } else {
        TransportError::Other
    }
}

impl HttpTransport for ReqwestTransport {
    fn prepare(&self, url: &str, limit: Duration) -> Result<(), TransportError> {
        // Refuse a foreign origin before any proxy lookup, so a rejected URL
        // cannot spend proxy/network work or later rate-limit quota.
        self.ensure_origin(url)?;
        self.client_for(url, limit).map(|_| ())
    }

    fn execute(&self, request: HttpRequest) -> Result<HttpResponse, TransportError> {
        let started = Instant::now();
        self.ensure_origin(&request.url)?;
        let client = self.client_for(&request.url, request.timeout)?;
        // The proxy lookup spends part of the request's time budget.
        let timeout = request
            .timeout
            .checked_sub(started.elapsed())
            .filter(|left| !left.is_zero())
            .ok_or(TransportError::Timeout)?;
        let builder = match request.method {
            HttpMethod::Get => client.get(&request.url),
            HttpMethod::Post => client.post(&request.url),
        }
        .timeout(timeout);
        let builder = match request.body {
            HttpBody::Empty => builder,
            HttpBody::Url(url) => builder.form(&[("url", url)]),
            HttpBody::File {
                file,
                identity,
                filename,
                length,
                progress,
            } => {
                let mut upload = {
                    let source = file.lock().map_err(|_| TransportError::Other)?;
                    if FileIdentity::from_file(&source)? != identity {
                        return Err(TransportError::Other);
                    }
                    source.try_clone().map_err(|_| TransportError::Other)?
                };
                upload
                    .seek(SeekFrom::Start(0))
                    .map_err(|_| TransportError::Other)?;
                let upload = ProgressReader {
                    file: upload,
                    bytes_read: 0,
                    last_reported: 0,
                    total: length,
                    progress,
                };
                let part = multipart::Part::reader_with_length(upload, length).file_name(filename);
                builder.multipart(multipart::Form::new().part("file", part))
            }
        };

        // Keep the keyed builder inside the send expression so it cannot be
        // confused with error/log data by static analysis.
        let response = if request.include_api_key {
            // Defence in depth: the API key must never be attached to a host
            // outside VirusTotal, even if a future caller derives the URL from
            // remote data. Upload URLs are pre-signed and never keyed.
            let official = is_official_api_url(&request.url);
            if !official {
                return Err(TransportError::Other);
            }
            builder.header("x-apikey", self.api_key.clone()).send()
        } else {
            builder.send()
        }
        .map_err(|error| classify_transport_error(error, request.method))?;
        let status = response.status().as_u16();
        use std::io::Read;
        let mut bytes = Vec::new();
        response
            .take((8 * 1024 * 1024 + 1) as u64)
            .read_to_end(&mut bytes)
            .map_err(|_error| TransportError::Other)?;
        if bytes.len() > 8 * 1024 * 1024 {
            return Err(TransportError::Other);
        }
        Ok(HttpResponse {
            status,
            body: bytes,
        })
    }
}

/// Whether a hash lookup miss may upload the file to VirusTotal. An upload
/// requires explicit consent and is bound to the SHA-256 the user reviewed.
#[derive(Clone, Copy)]
enum UploadPolicy<'a> {
    LookupOnly,
    Allowed { expected_sha256: &'a str },
}

pub struct VirusTotalClient {
    base_url: String,
    transport: Arc<dyn HttpTransport>,
    limiter: Arc<RateLimiter>,
    limits: VtRateLimits,
    daily_quota_file: Option<PathBuf>,
    resolver: Option<crate::net::HostResolver>,
    allow_test_upload_urls: bool,
}

impl VirusTotalClient {
    pub fn new(api_key: &str) -> AppResult<Self> {
        let mut client = Self::with_limiter(
            api_key,
            VT_API_BASE,
            Arc::new(ReqwestTransport::new(api_key)?),
            Arc::new(RateLimiter::new()),
            false,
        )?;
        client.resolver = Some(crate::net::system_resolve_host);
        Ok(client)
    }

    fn new_for_context(ctx: &Context, api_key: &str) -> AppResult<Self> {
        let state = ctx.shared_state(VtRateState::new)?;
        let mut client = Self::with_limiter(
            api_key,
            VT_API_BASE,
            Arc::new(ReqwestTransport::new(api_key)?),
            Arc::clone(&state.limiter),
            false,
        )?;
        client.limits = VtRateLimits::from_settings(&ctx.settings()?);
        client.daily_quota_file = Some(ctx.paths.data_dir.join(DAILY_QUOTA_FILE));
        client.resolver = Some(crate::net::system_resolve_host);
        Ok(client)
    }

    pub fn with_transport(
        api_key: &str,
        base_url: impl Into<String>,
        transport: Arc<dyn HttpTransport>,
    ) -> AppResult<Self> {
        Self::with_limiter(
            api_key,
            base_url,
            transport,
            Arc::new(RateLimiter::new()),
            false,
        )
    }

    pub fn with_transport_and_resolver(
        api_key: &str,
        base_url: impl Into<String>,
        transport: Arc<dyn HttpTransport>,
        resolver: crate::net::HostResolver,
    ) -> AppResult<Self> {
        let mut client = Self::with_limiter(
            api_key,
            base_url,
            transport,
            Arc::new(RateLimiter::new()),
            false,
        )?;
        client.resolver = Some(resolver);
        Ok(client)
    }

    /// Explicit test-only transport override for fake HTTP servers. Production
    /// clients must use `new`/`new_for_context`, which keep the official origin
    /// and upload-URL validation enabled.
    #[doc(hidden)]
    pub fn with_test_transport(
        api_key: &str,
        base_url: impl Into<String>,
        transport: Arc<dyn HttpTransport>,
    ) -> AppResult<Self> {
        Self::with_limiter(
            api_key,
            base_url,
            transport,
            Arc::new(RateLimiter::new()),
            true,
        )
    }

    #[doc(hidden)]
    pub fn with_test_transport_and_resolver(
        api_key: &str,
        base_url: impl Into<String>,
        transport: Arc<dyn HttpTransport>,
        resolver: crate::net::HostResolver,
    ) -> AppResult<Self> {
        let mut client = Self::with_limiter(
            api_key,
            base_url,
            transport,
            Arc::new(RateLimiter::new()),
            true,
        )?;
        client.resolver = Some(resolver);
        Ok(client)
    }

    fn with_limiter(
        api_key: &str,
        base_url: impl Into<String>,
        transport: Arc<dyn HttpTransport>,
        limiter: Arc<RateLimiter>,
        allow_test_upload_urls: bool,
    ) -> AppResult<Self> {
        if api_key.is_empty() {
            return Err("API key not configured".into());
        }
        Ok(Self {
            base_url: base_url.into().trim_end_matches('/').to_owned(),
            transport,
            limiter,
            limits: VtRateLimits::FREE_TIER,
            daily_quota_file: None,
            resolver: None,
            allow_test_upload_urls,
        })
    }

    /// Replaces the free-tier request budget. With `daily_quota_file` the daily
    /// count is kept on disk, so it survives restarts and is shared between
    /// processes; without it the count lives only in this process.
    pub fn with_rate_limits(
        mut self,
        limits: VtRateLimits,
        daily_quota_file: Option<PathBuf>,
    ) -> Self {
        self.limits = limits;
        self.daily_quota_file = daily_quota_file;
        self
    }

    pub fn calculate_sha256(
        path: &Path,
        cancelled: &std::sync::atomic::AtomicBool,
    ) -> AppResult<String> {
        PinnedFile::open(path)
            .map_err(str::to_owned)?
            .calculate_sha256(cancelled, None)
    }

    /// Look up the file's hash without uploading its contents.
    pub fn scan_file(
        &self,
        file_path: &str,
        cancelled: &std::sync::atomic::AtomicBool,
    ) -> VTScanResult {
        self.scan_file_with_policy(
            file_path,
            UploadPolicy::LookupOnly,
            cancelled,
            Arc::new(|_| {}),
            None,
        )
    }

    pub fn scan_file_with_progress(
        &self,
        file_path: &str,
        cancelled: &std::sync::atomic::AtomicBool,
        progress: ProgressCallback,
    ) -> VTScanResult {
        self.scan_file_with_policy(
            file_path,
            UploadPolicy::LookupOnly,
            cancelled,
            progress,
            None,
        )
    }

    /// Permit upload after a lookup miss. The expected hash binds the user's
    /// consent to the exact bytes that were reviewed, so a changed file is refused.
    pub fn scan_file_with_upload(
        &self,
        file_path: &str,
        expected_sha256: &str,
        cancelled: &std::sync::atomic::AtomicBool,
    ) -> VTScanResult {
        self.scan_file_with_upload_and_progress(
            file_path,
            expected_sha256,
            cancelled,
            Arc::new(|_| {}),
        )
    }

    pub fn scan_file_with_upload_and_progress(
        &self,
        file_path: &str,
        expected_sha256: &str,
        cancelled: &std::sync::atomic::AtomicBool,
        progress: ProgressCallback,
    ) -> VTScanResult {
        self.scan_file_with_policy(
            file_path,
            UploadPolicy::Allowed { expected_sha256 },
            cancelled,
            progress,
            None,
        )
    }

    fn scan_file_with_expected_identity(
        &self,
        file_path: &str,
        cancelled: &std::sync::atomic::AtomicBool,
        progress: ProgressCallback,
        expected_identity: Option<FileIdentity>,
    ) -> VTScanResult {
        self.scan_file_with_policy(
            file_path,
            UploadPolicy::LookupOnly,
            cancelled,
            progress,
            expected_identity,
        )
    }

    fn scan_file_with_policy(
        &self,
        file_path: &str,
        upload: UploadPolicy<'_>,
        cancelled: &std::sync::atomic::AtomicBool,
        progress: ProgressCallback,
        expected_identity: Option<FileIdentity>,
    ) -> VTScanResult {
        let started = Instant::now();
        let mut result = match path_from_wire(file_path) {
            Ok(path) => self.scan_file_inner(
                &path,
                file_path,
                upload,
                cancelled,
                &progress,
                expected_identity,
            ),
            Err(_) => VTScanResult::error(file_path, "", "Invalid file path"),
        };
        result.duration = started.elapsed().as_secs_f64();
        result
    }

    pub fn scan_url(
        &self,
        raw_url: &str,
        cancelled: &std::sync::atomic::AtomicBool,
    ) -> VTUrlScanResult {
        let started = Instant::now();
        let mut result = match validate_scan_url(raw_url) {
            Ok(url) => match self.check_url_resolution(&url) {
                Ok(()) => self.scan_url_inner(&url, cancelled),
                Err(message) => VTUrlScanResult::error(url.as_str(), message),
            },
            Err(message) => VTUrlScanResult::error("", message),
        };
        result.duration = started.elapsed().as_secs_f64();
        result
    }

    fn check_url_resolution(&self, url: &str) -> Result<(), &'static str> {
        let Some(resolver) = self.resolver else {
            return Ok(());
        };
        let parsed = Url::parse(url).map_err(|_| crate::net::PRIVATE_URL_ERROR)?;
        crate::net::validate_public_resolution(&parsed, resolver)
    }

    fn scan_url_inner(
        &self,
        url: &str,
        cancelled: &std::sync::atomic::AtomicBool,
    ) -> VTUrlScanResult {
        if cancelled.load(Ordering::Relaxed) {
            return VTUrlScanResult::error(url, "Scan cancelled");
        }
        let response = match self.request(
            HttpRequest {
                method: HttpMethod::Post,
                url: format!("{}/urls", self.base_url),
                timeout: VT_REQUEST_TIMEOUT,
                body: HttpBody::Url(url.to_owned()),
                include_api_key: true,
            },
            cancelled,
        ) {
            Ok(response) if response.status == 200 || response.status == 202 => response,
            Ok(response) if response.status == 429 => {
                let mut result = VTUrlScanResult::error(url, "API rate limit exceeded");
                result.status = VTScanStatus::RateLimited;
                return result;
            }
            Ok(response) if response.status == 401 => {
                return VTUrlScanResult::error(url, "Invalid API key")
            }
            Ok(response) if response.status == 403 => {
                return VTUrlScanResult::error(url, "API key lacks required permissions")
            }
            Ok(_) => return VTUrlScanResult::error(url, "URL submission failed"),
            Err(failure) => return url_request_failure(url, failure),
        };
        let Some(analysis_id) = serde_json::from_slice::<Value>(&response.body)
            .ok()
            .and_then(|value| value.get("data")?.get("id")?.as_str().map(str::to_owned))
            .filter(|id| valid_analysis_id(id))
        else {
            return VTUrlScanResult::error(url, "Invalid analysis response from VirusTotal");
        };
        let analysis_url = format!("https://www.virustotal.com/gui/analysis/{analysis_id}");
        self.poll_url_analysis(url, &analysis_id, &analysis_url, cancelled)
    }

    fn poll_url_analysis(
        &self,
        url: &str,
        analysis_id: &str,
        analysis_url: &str,
        cancelled: &std::sync::atomic::AtomicBool,
    ) -> VTUrlScanResult {
        let started = Instant::now();
        while started.elapsed() < ANALYSIS_MAX_WAIT {
            if cancelled.load(Ordering::Relaxed) {
                return VTUrlScanResult::error(url, "Scan cancelled");
            }
            let response = match self.request(
                HttpRequest {
                    method: HttpMethod::Get,
                    url: format!("{}/analyses/{analysis_id}", self.base_url),
                    timeout: VT_REQUEST_TIMEOUT,
                    body: HttpBody::Empty,
                    include_api_key: true,
                },
                cancelled,
            ) {
                Ok(response) if response.status == 200 => response,
                Ok(response) if response.status == 429 => {
                    let mut result = VTUrlScanResult::error(url, "API rate limit exceeded");
                    result.status = VTScanStatus::RateLimited;
                    result.analysis_id = Some(analysis_id.to_owned());
                    result.analysis_url = Some(analysis_url.to_owned());
                    return result;
                }
                Ok(response) if matches!(response.status, 401 | 403) => {
                    return VTUrlScanResult::error(url, "Invalid API key")
                }
                Ok(_) => return url_analysis_pending(url, analysis_id, analysis_url),
                Err(RequestFailure::Cancelled) => {
                    return VTUrlScanResult::error(url, "Scan cancelled")
                }
                Err(failure) => {
                    let message = match failure {
                        RequestFailure::RateLimited => "API rate limit exceeded",
                        RequestFailure::DailyLimit => DAILY_LIMIT_REACHED,
                        RequestFailure::Authentication | RequestFailure::Permission => {
                            "Invalid API key"
                        }
                        RequestFailure::Timeout => "Request timed out after retries",
                        RequestFailure::Connection => CONNECTION_FAILED,
                        RequestFailure::ProxyUnsupported => PROXY_UNSUPPORTED,
                        RequestFailure::Cancelled => "Scan cancelled",
                        RequestFailure::Other => "Request failed",
                    };
                    return VTUrlScanResult::error(url, message);
                }
            };
            let value = match serde_json::from_slice::<Value>(&response.body) {
                Ok(value) => value,
                Err(_) => {
                    return VTUrlScanResult::error(url, "Invalid analysis response from VirusTotal")
                }
            };
            let attributes = match value.get("data").and_then(|data| data.get("attributes")) {
                Some(attributes) => attributes,
                None => {
                    return VTUrlScanResult::error(
                        url,
                        "Malformed analysis response from VirusTotal",
                    )
                }
            };
            if attributes.get("status").and_then(Value::as_str) == Some("completed") {
                return parse_url_analysis(url, analysis_id, analysis_url, attributes);
            }
            if !interruptible_sleep(ANALYSIS_POLL_INTERVAL, cancelled) {
                return VTUrlScanResult::error(url, "Scan cancelled");
            }
        }
        url_analysis_pending(url, analysis_id, analysis_url)
    }

    fn scan_file_inner(
        &self,
        path: &Path,
        file_path: &str,
        upload: UploadPolicy<'_>,
        cancelled: &std::sync::atomic::AtomicBool,
        progress: &ProgressCallback,
        expected_identity: Option<FileIdentity>,
    ) -> VTScanResult {
        if cancelled.load(Ordering::Relaxed) {
            return VTScanResult::error(file_path, "", "Scan cancelled");
        }
        let file = match PinnedFile::open(path) {
            Ok(file) => file,
            Err(message) => return VTScanResult::error(file_path, "", message),
        };
        let size = file.identity.size;
        if expected_identity.is_some_and(|identity| identity != file.identity) {
            return VTScanResult::error(file_path, "", "Folder file changed after preview");
        }
        if size > VT_MAX_FILE_SIZE {
            let mut result = VTScanResult::empty(VTScanStatus::FileTooLarge, file_path, "");
            result.error_message = Some(format!(
                "File too large ({:.1}MB). Maximum size is 650MB",
                size as f64 / (1024.0 * 1024.0)
            ));
            return result;
        }
        if size == 0 {
            return VTScanResult::error(file_path, "", "Cannot scan empty files");
        }

        let sha256 = match file.calculate_sha256(cancelled, Some(progress)) {
            Ok(sha256) if file.unchanged() => sha256,
            Ok(_) => return VTScanResult::error(file_path, "", "File changed while hashing"),
            Err(message) => {
                return VTScanResult::error(
                    file_path,
                    "",
                    if message == "Scan cancelled" {
                        "Scan cancelled"
                    } else {
                        "Cannot read file"
                    },
                )
            }
        };
        if let UploadPolicy::Allowed { expected_sha256 } = upload {
            if !sha256.eq_ignore_ascii_case(expected_sha256) {
                return VTScanResult::error(file_path, &sha256, "File changed before upload");
            }
        }
        progress(VTProgress {
            stage: "checking",
            bytes_sent: size,
            bytes_total: size,
            analysis_url: None,
        });
        let mut result = self.check_file_hash(&sha256, cancelled);
        result.file_path = file_path.into();
        if result.status == VTScanStatus::NotFound {
            if let UploadPolicy::Allowed { .. } = upload {
                if !file.unchanged() {
                    return VTScanResult::error(file_path, &sha256, "File changed before upload");
                }
                result = self.upload_file(&file, file_path, &sha256, size, cancelled, progress);
            }
        }
        result
    }

    fn check_file_hash(
        &self,
        sha256: &str,
        cancelled: &std::sync::atomic::AtomicBool,
    ) -> VTScanResult {
        let request = HttpRequest {
            method: HttpMethod::Get,
            url: format!("{}/files/{sha256}", self.base_url),
            timeout: VT_REQUEST_TIMEOUT,
            body: HttpBody::Empty,
            include_api_key: true,
        };
        match self.request(request, cancelled) {
            Err(RequestFailure::Cancelled) => VTScanResult::error("", sha256, "Scan cancelled"),
            Err(RequestFailure::RateLimited) => {
                let mut result = VTScanResult::empty(VTScanStatus::RateLimited, "", sha256);
                result.error_message = Some("API rate limit exceeded".into());
                result
            }
            Err(RequestFailure::DailyLimit) => {
                let mut result = VTScanResult::empty(VTScanStatus::RateLimited, "", sha256);
                result.error_message = Some(DAILY_LIMIT_REACHED.into());
                result
            }
            Err(RequestFailure::Authentication) => {
                VTScanResult::error("", sha256, "Invalid API key")
            }
            Err(RequestFailure::Permission) => {
                VTScanResult::error("", sha256, "API key lacks required permissions")
            }
            Err(RequestFailure::Timeout) => {
                VTScanResult::error("", sha256, "Request timed out after retries")
            }
            Err(RequestFailure::Connection) => VTScanResult::error("", sha256, CONNECTION_FAILED),
            Err(RequestFailure::ProxyUnsupported) => {
                VTScanResult::error("", sha256, PROXY_UNSUPPORTED)
            }
            Err(RequestFailure::Other) => VTScanResult::error("", sha256, "Request failed"),
            Ok(response) if response.status == 404 => {
                VTScanResult::empty(VTScanStatus::NotFound, "", sha256)
            }
            Ok(response) if response.status != 200 => {
                VTScanResult::error("", sha256, "API request failed")
            }
            Ok(response) => match serde_json::from_slice(&response.body) {
                Ok(value) => self.parse_file_report(&value, sha256),
                Err(_) => VTScanResult::error("", sha256, "Invalid JSON response from API"),
            },
        }
    }

    fn upload_file(
        &self,
        file: &PinnedFile,
        file_path: &str,
        sha256: &str,
        length: u64,
        cancelled: &std::sync::atomic::AtomicBool,
        progress: &ProgressCallback,
    ) -> VTScanResult {
        let upload_url = if length <= VT_DIRECT_UPLOAD_MAX {
            format!("{}/files", self.base_url)
        } else {
            let request = HttpRequest {
                method: HttpMethod::Get,
                url: format!("{}/files/upload_url", self.base_url),
                timeout: VT_REQUEST_TIMEOUT,
                body: HttpBody::Empty,
                include_api_key: true,
            };
            let response = match self.request(request, cancelled) {
                Ok(response) => response,
                Err(failure) => return request_failure_result(file_path, sha256, failure),
            };
            if response.status != 200 {
                return VTScanResult::error(
                    file_path,
                    sha256,
                    "Failed to obtain upload URL for large file",
                );
            }
            match serde_json::from_slice::<Value>(&response.body)
                .ok()
                .and_then(|value| value.get("data").and_then(Value::as_str).map(str::to_owned))
            {
                Some(raw_url) => {
                    if !is_allowed_upload_url(&raw_url, &self.base_url, self.allow_test_upload_urls)
                    {
                        return VTScanResult::error(
                            file_path,
                            sha256,
                            "Failed to obtain upload URL for large file",
                        );
                    }
                    raw_url
                }
                _ => {
                    return VTScanResult::error(
                        file_path,
                        sha256,
                        "Failed to obtain upload URL for large file",
                    )
                }
            }
        };

        if !file.unchanged() {
            return VTScanResult::error(file_path, sha256, "File changed before upload");
        }
        progress(VTProgress {
            stage: "uploading",
            bytes_sent: 0,
            bytes_total: length,
            analysis_url: None,
        });
        let request = HttpRequest {
            method: HttpMethod::Post,
            url: upload_url,
            timeout: VT_UPLOAD_TIMEOUT,
            body: HttpBody::File {
                file: Arc::clone(&file.file),
                identity: file.identity,
                filename: file.filename.clone(),
                length,
                progress: Some(Arc::clone(progress)),
            },
            include_api_key: false,
        };
        let response = match self.request(request, cancelled) {
            Ok(response) if file.unchanged() => response,
            Ok(_) => return VTScanResult::error(file_path, sha256, "File changed during upload"),
            Err(failure) => return request_failure_result(file_path, sha256, failure),
        };
        if response.status != 200 {
            return VTScanResult::error(file_path, sha256, "Upload failed");
        }
        let analysis_id = serde_json::from_slice::<Value>(&response.body)
            .ok()
            .and_then(|value| value.get("data")?.get("id")?.as_str().map(str::to_owned));
        match analysis_id.filter(|id| valid_analysis_id(id)) {
            Some(analysis_id) => {
                progress(VTProgress {
                    stage: "analyzing",
                    bytes_sent: length,
                    bytes_total: length,
                    analysis_url: Some(format!(
                        "https://www.virustotal.com/gui/analysis/{analysis_id}"
                    )),
                });
                self.poll_analysis(&analysis_id, file_path, sha256, cancelled)
            }
            None => {
                if !interruptible_sleep(ANALYSIS_POLL_INTERVAL, cancelled) {
                    return VTScanResult::error(file_path, sha256, "Scan cancelled");
                }
                self.completed_hash_result(sha256, file_path, cancelled)
            }
        }
    }

    fn completed_hash_result(
        &self,
        sha256: &str,
        file_path: &str,
        cancelled: &std::sync::atomic::AtomicBool,
    ) -> VTScanResult {
        let mut result = self.check_file_hash(sha256, cancelled);
        result.file_path = file_path.into();
        // A transient 404 right after a completed upload is not a verdict.
        if result.status == VTScanStatus::NotFound {
            result.status = VTScanStatus::Pending;
            result.error_message = Some("Analysis still in progress".into());
        }
        result
    }

    fn poll_analysis(
        &self,
        analysis_id: &str,
        file_path: &str,
        sha256: &str,
        cancelled: &std::sync::atomic::AtomicBool,
    ) -> VTScanResult {
        let started = Instant::now();
        while started.elapsed() < ANALYSIS_MAX_WAIT {
            if cancelled.load(Ordering::Relaxed) {
                return VTScanResult::error(file_path, sha256, "Scan cancelled");
            }
            let request = HttpRequest {
                method: HttpMethod::Get,
                url: format!("{}/analyses/{analysis_id}", self.base_url),
                timeout: VT_REQUEST_TIMEOUT,
                body: HttpBody::Empty,
                include_api_key: true,
            };
            match self.request(request, cancelled) {
                Ok(response) if response.status == 200 => {
                    let state = serde_json::from_slice::<Value>(&response.body)
                        .ok()
                        .and_then(|value| {
                            value
                                .get("data")?
                                .get("attributes")?
                                .get("status")?
                                .as_str()
                                .map(str::to_owned)
                        });
                    if state.as_deref() == Some("completed") {
                        return self.completed_hash_result(sha256, file_path, cancelled);
                    }
                }
                Ok(_response) => {
                    // A non-200/parse failure is not a "clean" verdict. Only
                    // a genuine not-found hash lookup is a safe fallback.
                    let mut result = self.check_file_hash(sha256, cancelled);
                    result.file_path = file_path.into();
                    if result.status == VTScanStatus::NotFound {
                        result.status = VTScanStatus::Pending;
                        result.error_message = Some("Analysis still in progress".into());
                    }
                    return result;
                }
                Err(RequestFailure::RateLimited) => {
                    let mut result =
                        VTScanResult::error(file_path, sha256, "API rate limit exceeded");
                    result.status = VTScanStatus::RateLimited;
                    return result;
                }
                Err(RequestFailure::Authentication | RequestFailure::Permission) => {
                    return VTScanResult::error(file_path, sha256, "Invalid API key")
                }
                Err(RequestFailure::Cancelled) => {
                    return VTScanResult::error(file_path, sha256, "Scan cancelled")
                }
                Err(_) => return VTScanResult::error(file_path, sha256, "Request failed"),
            }
            if !interruptible_sleep(ANALYSIS_POLL_INTERVAL, cancelled) {
                return VTScanResult::error(file_path, sha256, "Scan cancelled");
            }
        }
        let mut result = self.check_file_hash(sha256, cancelled);
        result.file_path = file_path.into();
        if result.status == VTScanStatus::NotFound {
            result.status = VTScanStatus::Pending;
            result.error_message = Some("Analysis still in progress".into());
        }
        result
    }

    fn parse_file_report(&self, value: &Value, sha256: &str) -> VTScanResult {
        let Some(attributes) = value.get("data").and_then(|data| data.get("attributes")) else {
            return VTScanResult::error(
                "",
                sha256,
                "Malformed response: missing report attributes",
            );
        };
        let Some(stats) = attributes
            .get("last_analysis_stats")
            .and_then(Value::as_object)
            .cloned()
            .filter(|stats| !stats.is_empty() && stats.values().any(|value| value.is_u64()))
        else {
            return VTScanResult::error("", sha256, "Malformed response: missing analysis stats");
        };
        let malicious = stats.get("malicious").and_then(Value::as_u64).unwrap_or(0);
        let suspicious = stats.get("suspicious").and_then(Value::as_u64).unwrap_or(0);
        // Only engines that produced a verdict count; type-unsupported, timeout and
        // failure entries did not scan the file (matches the VirusTotal web page).
        let total_engines = ["malicious", "suspicious", "undetected", "harmless"]
            .into_iter()
            .filter_map(|category| stats.get(category).and_then(Value::as_u64))
            .fold(0, u64::saturating_add);
        let detection_details = attributes
            .get("last_analysis_results")
            .and_then(Value::as_object)
            .map(|results| {
                results
                    .iter()
                    .filter_map(|(engine_name, detail)| {
                        let category = detail.get("category")?.as_str()?;
                        (category == "malicious" || category == "suspicious").then(|| VTDetection {
                            engine_name: crate::common::sanitize_line(engine_name),
                            category: crate::common::sanitize_line(category),
                            result: detail
                                .get("result")
                                .and_then(Value::as_str)
                                .map(crate::common::sanitize_line),
                        })
                    })
                    .collect()
            })
            .unwrap_or_default();
        let detections = malicious + suspicious;
        VTScanResult {
            status: if detections > 0 {
                VTScanStatus::Detected
            } else {
                VTScanStatus::Clean
            },
            file_path: String::new(),
            sha256: sha256.into(),
            detections,
            total_engines,
            detection_details,
            scan_date: attributes
                .get("last_analysis_date")
                .and_then(Value::as_i64)
                .and_then(unix_timestamp_iso8601),
            permalink: Some(format!("https://www.virustotal.com/gui/file/{sha256}")),
            error_message: None,
            duration: 0.0,
        }
    }

    fn request(
        &self,
        request: HttpRequest,
        cancelled: &std::sync::atomic::AtomicBool,
    ) -> Result<HttpResponse, RequestFailure> {
        for attempt in 0..VT_MAX_RETRIES {
            // Settle the proxy route first: a failed lookup never reaches VirusTotal, so it
            // must not spend a minute slot or a unit of the daily quota.
            let prepared = self.transport.prepare(&request.url, request.timeout);
            let response = match prepared {
                Ok(()) => {
                    // Every attempt past this point can reach VirusTotal and count against
                    // the key's quota.
                    self.wait_for_rate_limit(cancelled)?;
                    if cancelled.load(Ordering::Relaxed) {
                        return Err(RequestFailure::Cancelled);
                    }
                    self.transport.execute(request.clone())
                }
                Err(error) => Err(error),
            };
            let file_upload = matches!(request.body, HttpBody::File { .. });
            match response {
                Ok(response) if response.status == 429 => return Err(RequestFailure::RateLimited),
                Ok(response) if response.status == 401 => {
                    return Err(RequestFailure::Authentication)
                }
                Ok(response) if response.status == 403 => return Err(RequestFailure::Permission),
                Ok(response) => return Ok(response),
                Err(TransportError::Timeout) if attempt + 1 == VT_MAX_RETRIES => {
                    return Err(RequestFailure::Timeout);
                }
                Err(TransportError::Connection) if attempt + 1 == VT_MAX_RETRIES => {
                    return Err(RequestFailure::Connection);
                }
                Err(TransportError::Other) => return Err(RequestFailure::Other),
                Err(TransportError::ProxyUnsupported) => {
                    return Err(RequestFailure::ProxyUnsupported)
                }
                Err(TransportError::Timeout | TransportError::Connection) if file_upload => {
                    return Err(RequestFailure::Timeout);
                }
                Err(TransportError::Timeout | TransportError::Connection) => {
                    let delay = VT_RETRY_BASE_DELAY.saturating_mul(1u32 << attempt);
                    if !interruptible_sleep(delay, cancelled) {
                        return Err(RequestFailure::Cancelled);
                    }
                }
            }
        }
        Err(RequestFailure::Other)
    }

    fn wait_for_rate_limit(
        &self,
        cancelled: &std::sync::atomic::AtomicBool,
    ) -> Result<(), RequestFailure> {
        loop {
            if cancelled.load(Ordering::Relaxed) {
                return Err(RequestFailure::Cancelled);
            }
            // An exhausted day fails at once instead of waiting for the minute window.
            if !self.daily_budget(false, cancelled)? {
                return Err(RequestFailure::DailyLimit);
            }
            let slot: Result<Instant, Duration> = {
                let mut history = self
                    .limiter
                    .history
                    .lock()
                    .map_err(|_| RequestFailure::Other)?;
                let now = Instant::now();
                history
                    .minute_requests
                    .retain(|timestamp| now.duration_since(*timestamp) < VT_RATE_LIMIT_WINDOW);
                if self.limits.per_minute == 0
                    || history.minute_requests.len() < self.limits.per_minute
                {
                    let pending = now + PENDING_SLOT_HOLD;
                    history.minute_requests.push(pending);
                    Ok(pending)
                } else {
                    let oldest = history.minute_requests.iter().min().copied();
                    Err(oldest.map_or(Duration::ZERO, |oldest| {
                        VT_RATE_LIMIT_WINDOW.saturating_sub(now.duration_since(oldest))
                    }))
                }
            };
            match slot {
                Ok(slot) => {
                    // The quota file is locked outside the in-process mutex, so other
                    // scans, cancellation and deadlines are not held up by another process.
                    let daily = self.daily_budget(true, cancelled);
                    if !matches!(daily, Ok(true)) {
                        self.release_minute_slot(slot, None);
                    }
                    if !daily? {
                        return Err(RequestFailure::DailyLimit);
                    }
                    // The minute window starts when the request is sent.
                    self.release_minute_slot(slot, Some(Instant::now()));
                    return Ok(());
                }
                Err(wait) => {
                    if !interruptible_sleep(wait.min(Duration::from_secs(5)), cancelled) {
                        return Err(RequestFailure::Cancelled);
                    }
                }
            }
        }
    }

    /// Drops a pending minute slot, or with `sent` turns it into a sent request.
    fn release_minute_slot(&self, slot: Instant, sent: Option<Instant>) {
        if let Ok(mut history) = self.limiter.history.lock() {
            if let Some(index) = history.minute_requests.iter().rposition(|t| *t == slot) {
                match sent {
                    Some(sent) => history.minute_requests[index] = sent,
                    None => {
                        history.minute_requests.remove(index);
                    }
                }
            }
        }
    }

    /// Checks the daily budget and, with `reserve`, counts one request against
    /// it. The on-disk count is authoritative; the in-memory one is the
    /// fallback when the quota file cannot be used.
    fn daily_budget(
        &self,
        reserve: bool,
        cancelled: &std::sync::atomic::AtomicBool,
    ) -> Result<bool, RequestFailure> {
        let on_disk = match &self.daily_quota_file {
            Some(path) => match daily_quota(
                path,
                self.limits.per_day,
                SystemTime::now(),
                reserve,
                &|| {
                    if cancelled.load(Ordering::Relaxed) {
                        Err(RequestFailure::Cancelled)
                    } else {
                        Ok(())
                    }
                },
            ) {
                Ok(allowed) => Some(allowed),
                Err(QuotaError::Aborted(failure)) => return Err(failure),
                Err(QuotaError::Unavailable) => None,
            },
            None => None,
        };
        let mut history = self
            .limiter
            .history
            .lock()
            .map_err(|_| RequestFailure::Other)?;
        let now = Instant::now();
        history
            .daily_requests
            .retain(|timestamp| now.duration_since(*timestamp) < VT_DAILY_RATE_LIMIT_WINDOW);
        let allowed = on_disk.unwrap_or_else(|| {
            self.limits.per_day == 0 || history.daily_requests.len() < self.limits.per_day
        });
        if allowed && reserve {
            history.daily_requests.push(now);
        }
        Ok(allowed)
    }
}

/// Requests per wall-clock minute (Unix minute, count) within the last day.
#[derive(Default, Serialize, Deserialize)]
struct DailyQuota {
    minutes: Vec<(u64, u64)>,
}

#[derive(Debug)]
enum QuotaError {
    /// The scan was cancelled while waiting for the lock.
    Aborted(RequestFailure),
    /// The quota file cannot be used; the caller falls back to memory.
    Unavailable,
}

/// Reads the shared daily count under a file lock and, with `reserve`,
/// records one request if the budget allows it. Returns whether it does.
/// Minute buckets keep the file small for any limit; a request expires up to
/// one minute early, which is well within VirusTotal's own accounting.
/// A missing or unparsable file starts empty; any other read error leaves the
/// file untouched. A check without `reserve` reads without the lock, since the
/// file is only ever replaced whole, so it never waits for another process.
fn daily_quota(
    path: &Path,
    per_day: usize,
    now: SystemTime,
    reserve: bool,
    proceed: &dyn Fn() -> Result<(), RequestFailure>,
) -> Result<bool, QuotaError> {
    let directory = path.parent().ok_or(QuotaError::Unavailable)?;
    if !reserve {
        return quota_allows(path, per_day, now, false);
    }
    std::fs::create_dir_all(directory).map_err(|_| QuotaError::Unavailable)?;
    let lock = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW)
        .open(directory.join(DAILY_QUOTA_LOCK_FILE))
        .map_err(|_| QuotaError::Unavailable)?;
    let contended = fs2::lock_contended_error().raw_os_error();
    proceed().map_err(QuotaError::Aborted)?;
    loop {
        match fs2::FileExt::try_lock_exclusive(&lock) {
            Ok(()) => break,
            Err(error) if error.raw_os_error() == contended => {
                proceed().map_err(QuotaError::Aborted)?;
                thread::sleep(Duration::from_millis(10));
            }
            Err(_) => return Err(QuotaError::Unavailable),
        }
    }
    let result = proceed()
        .map_err(QuotaError::Aborted)
        .and_then(|()| quota_allows(path, per_day, now, true));
    let _ = fs2::FileExt::unlock(&lock);
    result
}

/// Counts the requests in the quota file and, with `reserve`, records one if
/// the budget allows it. Writing needs the caller to hold the quota lock.
fn quota_allows(
    path: &Path,
    per_day: usize,
    now: SystemTime,
    reserve: bool,
) -> Result<bool, QuotaError> {
    let minute = now
        .duration_since(UNIX_EPOCH)
        .map_err(|_| QuotaError::Unavailable)?
        .as_secs()
        / 60;
    let window = VT_DAILY_RATE_LIMIT_WINDOW.as_secs() / 60;
    let mut quota = match std::fs::read(path) {
        Ok(bytes) => serde_json::from_slice::<DailyQuota>(&bytes).unwrap_or_default(),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => DailyQuota::default(),
        Err(_) => return Err(QuotaError::Unavailable),
    };
    // A clock that moved backwards must not keep old requests forever.
    quota
        .minutes
        .retain(|(start, _)| minute.abs_diff(*start) < window);
    let used = quota
        .minutes
        .iter()
        .fold(0u64, |total, (_, count)| total.saturating_add(*count));
    if per_day != 0 && used >= per_day as u64 {
        return Ok(false);
    }
    if reserve {
        match quota.minutes.iter_mut().find(|(start, _)| *start == minute) {
            Some((_, count)) => *count = count.saturating_add(1),
            None => quota.minutes.push((minute, 1)),
        }
        let bytes = serde_json::to_vec(&quota).map_err(|_| QuotaError::Unavailable)?;
        crate::common::atomic_write(path, &bytes, 0o600).map_err(|_| QuotaError::Unavailable)?;
    }
    Ok(true)
}

#[derive(Debug, Clone, Copy)]
enum RequestFailure {
    Cancelled,
    RateLimited,
    DailyLimit,
    Authentication,
    Permission,
    Timeout,
    Connection,
    ProxyUnsupported,
    Other,
}

fn tr(ctx: &Context, message: &str) -> String {
    crate::i18n::translate(ctx, message)
}

/// Translate a known static error literal. Dynamic host text is never passed
/// to gettext: xgettext cannot extract it, so it would ship English-only.
fn localize_known(ctx: &Context, message: &str) -> String {
    match message {
        "Scan cancelled" => tr(ctx, "Scan cancelled"),
        "API rate limit exceeded" => tr(ctx, "API rate limit exceeded"),
        DAILY_LIMIT_REACHED => tr(ctx, "Daily VirusTotal request limit reached. Try again later or raise the limit in Preferences."),
        "Invalid API key" => tr(ctx, "Invalid API key"),
        "Request timed out after retries" => tr(ctx, "Request timed out after retries"),
        CONNECTION_FAILED => tr(
            ctx,
            // Translators: Keep HTTPS_PROXY unchanged; it is the name of an environment variable.
            "Could not connect to VirusTotal. If your network requires a proxy, set it in the system proxy settings or in HTTPS_PROXY.",
        ),
        PROXY_UNSUPPORTED => tr(
            ctx,
            // Translators: Keep HTTPS_PROXY unchanged; it is the name of an environment variable.
            "The system proxy settings only offer a SOCKS proxy, which VirusTotal lookups cannot use. Configure an HTTP proxy or set HTTPS_PROXY.",
        ),
        "Request failed" => tr(ctx, "Request failed"),
        "API request failed" => tr(ctx, "API request failed"),
        "Invalid JSON response from API" => tr(ctx, "Invalid JSON response from API"),
        "Upload failed" => tr(ctx, "Upload failed"),
        "Analysis still in progress" => tr(ctx, "Analysis still in progress"),
        "Malformed response: missing analysis stats" => {
            tr(ctx, "Malformed response: missing analysis stats")
        }
        "API key not configured" => tr(ctx, "API key not configured"),
        "Invalid URL" => tr(ctx, "Invalid URL"),
        "Only HTTP and HTTPS URLs without embedded credentials can be submitted" => tr(
            ctx,
            "Only HTTP and HTTPS URLs without embedded credentials can be submitted",
        ),
        "Private and local network addresses cannot be submitted" => tr(
            ctx,
            "Private and local network addresses cannot be submitted",
        ),
        "API key lacks required permissions" => tr(ctx, "API key lacks required permissions"),
        _ => message.to_owned(),
    }
}

fn localize_result(ctx: &Context, result: &mut VTScanResult) {
    let Some(message) = result.error_message.take() else {
        return;
    };
    let localized = if let Some(size) = message
        .strip_prefix("File too large (")
        .and_then(|value| value.strip_suffix("MB). Maximum size is 650MB"))
    {
        tr(ctx, "File too large ({size}MB). Maximum size is {max}MB")
            .replace("{size}", size)
            .replace("{max}", "650")
    } else if message == "Invalid file path" {
        tr(ctx, "Invalid file path")
    } else if message == "Path is not a regular file" {
        tr(ctx, "Path is not a regular file")
    } else if message == "File changed while hashing" {
        tr(ctx, "File changed while hashing")
    } else if message == "File changed before upload" {
        tr(ctx, "File changed before upload")
    } else if message == "File changed during upload" {
        tr(ctx, "File changed during upload")
    } else {
        localize_known(ctx, &message)
    };
    result.error_message = Some(localized);
}

fn save_log(ctx: &Context, result: &VTScanResult) {
    let (status, summary) = match result.status {
        VTScanStatus::Clean => ("clean", tr(ctx, "VirusTotal: Clean scan")),
        VTScanStatus::Detected if result.detections > 0 && result.total_engines > 0 => (
            "infected",
            tr(
                ctx,
                "VirusTotal: {detections}/{total} engines detected threats",
            )
            .replace("{detections}", &result.detections.to_string())
            .replace("{total}", &result.total_engines.to_string()),
        ),
        VTScanStatus::Detected => ("infected", tr(ctx, "VirusTotal: Threats detected")),
        VTScanStatus::RateLimited => ("error", tr(ctx, "VirusTotal: Rate limit exceeded")),
        VTScanStatus::Pending => ("pending", tr(ctx, "VirusTotal: Analysis pending")),
        VTScanStatus::NotFound => (
            "unknown",
            tr(ctx, "VirusTotal: File not previously analyzed"),
        ),
        VTScanStatus::FileTooLarge => ("error", tr(ctx, "VirusTotal: File too large for upload")),
        VTScanStatus::Error => ("error", tr(ctx, "VirusTotal: Scan error")),
    };
    let mut details = Vec::new();
    if result.total_engines > 0 {
        details.push(
            tr(ctx, "Detections: {detections}/{total}")
                .replace("{detections}", &result.detections.to_string())
                .replace("{total}", &result.total_engines.to_string()),
        );
    }
    for detection in &result.detection_details {
        details.push(format!(
            "{} ({}): {}",
            detection.engine_name,
            detection.category,
            detection.result.as_deref().unwrap_or("unknown")
        ));
    }
    if let Some(error) = &result.error_message {
        details.push(tr(ctx, "Error: {error}").replace("{error}", error));
    }
    let _ = crate::logs::save(
        ctx,
        json!({
            "type": "virustotal",
            "status": status,
            "summary": summary,
            "details": details.join("\n"),
            // History never stores directories; the file name and hash identify the scan.
            "path": Value::Null,
            "file_name": path_from_wire(&result.file_path)
                .ok()
                .and_then(|path| path.file_name().map(|name| name.to_string_lossy().into_owned())),
            "sha256": (!result.sha256.is_empty()).then_some(&result.sha256),
            "duration": result.duration,
            "scheduled": false,
        }),
    );
}

fn save_url_log(ctx: &Context, result: &VTUrlScanResult) {
    let (status, summary) = match result.status {
        VTScanStatus::Clean => ("clean", tr(ctx, "VirusTotal URL: Clean scan")),
        VTScanStatus::Detected if result.detections > 0 && result.total_engines > 0 => (
            "infected",
            tr(
                ctx,
                "VirusTotal URL: {detections}/{total} engines detected threats",
            )
            .replace("{detections}", &result.detections.to_string())
            .replace("{total}", &result.total_engines.to_string()),
        ),
        VTScanStatus::Detected => ("infected", tr(ctx, "VirusTotal URL: Threats detected")),
        VTScanStatus::RateLimited => ("error", tr(ctx, "VirusTotal URL: Rate limit exceeded")),
        VTScanStatus::Pending => ("pending", tr(ctx, "VirusTotal URL: Analysis pending")),
        VTScanStatus::NotFound => ("unknown", tr(ctx, "VirusTotal URL: Analysis unavailable")),
        VTScanStatus::FileTooLarge => ("error", tr(ctx, "VirusTotal URL: Scan error")),
        VTScanStatus::Error => ("error", tr(ctx, "VirusTotal URL: Scan error")),
    };
    let mut details = Vec::new();
    if let Some(analysis_id) = &result.analysis_id {
        details.push(format!("Analysis ID: {analysis_id}"));
    }
    if result.total_engines > 0 {
        details.push(
            tr(ctx, "Detections: {detections}/{total}")
                .replace("{detections}", &result.detections.to_string())
                .replace("{total}", &result.total_engines.to_string()),
        );
    }
    for detection in &result.detection_details {
        details.push(format!(
            "{} ({}): {}",
            detection.engine_name,
            detection.category,
            detection.result.as_deref().unwrap_or("unknown")
        ));
    }
    if let Some(error) = &result.error_message {
        details.push(tr(ctx, "Error: {error}").replace("{error}", error));
    }
    let _ = crate::logs::save(
        ctx,
        json!({
            "type": "virustotal",
            "status": status,
            "summary": summary,
            "details": details.join("\n"),
            "path": Value::Null,
            "sha256": (!result.sha256.is_empty()).then_some(&result.sha256),
            "duration": result.duration,
            "scheduled": false,
        }),
    );
}

fn request_failure_result(file_path: &str, sha256: &str, failure: RequestFailure) -> VTScanResult {
    match failure {
        RequestFailure::RateLimited => {
            let mut result = VTScanResult::empty(VTScanStatus::RateLimited, file_path, sha256);
            result.error_message = Some("API rate limit exceeded".into());
            result
        }
        RequestFailure::DailyLimit => {
            let mut result = VTScanResult::empty(VTScanStatus::RateLimited, file_path, sha256);
            result.error_message = Some(DAILY_LIMIT_REACHED.into());
            result
        }
        RequestFailure::Cancelled => VTScanResult::error(file_path, sha256, "Scan cancelled"),
        RequestFailure::Authentication => VTScanResult::error(file_path, sha256, "Invalid API key"),
        RequestFailure::Permission => {
            VTScanResult::error(file_path, sha256, "API key lacks required permissions")
        }
        RequestFailure::Timeout => {
            VTScanResult::error(file_path, sha256, "Request timed out after retries")
        }
        RequestFailure::Connection => VTScanResult::error(file_path, sha256, CONNECTION_FAILED),
        RequestFailure::ProxyUnsupported => {
            VTScanResult::error(file_path, sha256, PROXY_UNSUPPORTED)
        }
        RequestFailure::Other => VTScanResult::error(file_path, sha256, "Request failed"),
    }
}

fn validate_scan_url(input: &str) -> Result<String, &'static str> {
    let input = input.trim();
    if input.is_empty() || input.len() > 8192 || input.chars().any(char::is_control) {
        return Err("Invalid URL");
    }
    let parsed = Url::parse(input).map_err(|_| "Invalid URL")?;
    if !matches!(parsed.scheme(), "http" | "https")
        || parsed.host_str().is_none()
        || !parsed.username().is_empty()
        || parsed.password().is_some()
    {
        return Err("Only HTTP and HTTPS URLs without embedded credentials can be submitted");
    }
    // The remote service fetches this URL; a literal private address or a
    // local hostname would disclose an internal endpoint to it.
    if let Some(host) = parsed.host_str() {
        let lower = host.trim_end_matches('.').to_ascii_lowercase();
        if lower == "localhost" || lower.ends_with(".localhost") || lower == "::1" {
            return Err("Private and local network addresses cannot be submitted");
        }
    }
    if let Some(ip) = match parsed.host() {
        Some(url::Host::Ipv4(ip)) => Some(std::net::IpAddr::V4(ip)),
        Some(url::Host::Ipv6(ip)) => Some(std::net::IpAddr::V6(ip)),
        _ => None,
    } {
        let local = match ip {
            std::net::IpAddr::V4(v4) => {
                v4.is_loopback() || v4.is_private() || v4.is_link_local() || v4.is_unspecified()
            }
            std::net::IpAddr::V6(v6) => {
                v6.is_loopback()
                    || v6.is_unspecified()
                    || v6.is_unique_local()
                    || v6.is_unicast_link_local()
                    || v6.to_ipv4().is_some_and(|mapped| {
                        mapped.is_loopback()
                            || mapped.is_private()
                            || mapped.is_link_local()
                            || mapped.is_unspecified()
                    })
            }
        };
        if local {
            return Err("Private and local network addresses cannot be submitted");
        }
    }
    Ok(parsed.to_string())
}

fn valid_analysis_id(id: &str) -> bool {
    !id.is_empty()
        && id.len() <= 256
        && id
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || byte == b'-')
}

fn url_request_failure(url: &str, failure: RequestFailure) -> VTUrlScanResult {
    let mut result = match failure {
        RequestFailure::Cancelled => VTUrlScanResult::error(url, "Scan cancelled"),
        RequestFailure::RateLimited => VTUrlScanResult::error(url, "API rate limit exceeded"),
        RequestFailure::DailyLimit => VTUrlScanResult::error(url, DAILY_LIMIT_REACHED),
        RequestFailure::Authentication => VTUrlScanResult::error(url, "Invalid API key"),
        RequestFailure::Permission => {
            VTUrlScanResult::error(url, "API key lacks required permissions")
        }
        RequestFailure::Timeout => VTUrlScanResult::error(url, "Request timed out after retries"),
        RequestFailure::Connection => VTUrlScanResult::error(url, CONNECTION_FAILED),
        RequestFailure::ProxyUnsupported => VTUrlScanResult::error(url, PROXY_UNSUPPORTED),
        RequestFailure::Other => VTUrlScanResult::error(url, "Request failed"),
    };
    if matches!(
        failure,
        RequestFailure::RateLimited | RequestFailure::DailyLimit
    ) {
        result.status = VTScanStatus::RateLimited;
    }
    result
}

fn url_analysis_pending(url: &str, analysis_id: &str, analysis_url: &str) -> VTUrlScanResult {
    VTUrlScanResult {
        status: VTScanStatus::Pending,
        url: url.to_owned(),
        sha256: sha256_hex(url),
        analysis_id: Some(analysis_id.to_owned()),
        detections: 0,
        total_engines: 0,
        detection_details: Vec::new(),
        analysis_url: Some(analysis_url.to_owned()),
        error_message: Some("Analysis is still processing; open VirusTotal to check later".into()),
        duration: 0.0,
    }
}

fn parse_url_analysis(
    url: &str,
    analysis_id: &str,
    analysis_url: &str,
    attributes: &Value,
) -> VTUrlScanResult {
    let Some(stats) = attributes
        .get("stats")
        .and_then(Value::as_object)
        .cloned()
        .filter(|stats| !stats.is_empty() && stats.values().any(|value| value.is_u64()))
    else {
        return VTUrlScanResult::error(url, "Malformed response: missing analysis stats");
    };
    let detections = stats.get("malicious").and_then(Value::as_u64).unwrap_or(0)
        + stats.get("suspicious").and_then(Value::as_u64).unwrap_or(0);
    // Only engines that produced a verdict count, matching the file report.
    let total_engines = ["malicious", "suspicious", "undetected", "harmless"]
        .into_iter()
        .filter_map(|category| stats.get(category).and_then(Value::as_u64))
        .fold(0, u64::saturating_add);
    let detection_details = attributes
        .get("results")
        .and_then(Value::as_object)
        .map(|results| {
            results
                .iter()
                .filter_map(|(engine_name, detail)| {
                    let category = detail.get("category")?.as_str()?;
                    (category == "malicious" || category == "suspicious").then(|| VTDetection {
                        engine_name: crate::common::sanitize_line(engine_name),
                        category: crate::common::sanitize_line(category),
                        result: detail
                            .get("result")
                            .and_then(Value::as_str)
                            .map(crate::common::sanitize_line),
                    })
                })
                .collect()
        })
        .unwrap_or_default();
    VTUrlScanResult {
        status: if detections > 0 {
            VTScanStatus::Detected
        } else {
            VTScanStatus::Clean
        },
        url: url.to_owned(),
        sha256: sha256_hex(url),
        analysis_id: Some(analysis_id.to_owned()),
        detections,
        total_engines,
        detection_details,
        analysis_url: Some(analysis_url.to_owned()),
        error_message: None,
        duration: 0.0,
    }
}

fn interruptible_sleep(duration: Duration, cancelled: &std::sync::atomic::AtomicBool) -> bool {
    let deadline = Instant::now() + duration;
    while Instant::now() < deadline {
        if cancelled.load(Ordering::Relaxed) {
            return false;
        }
        thread::sleep((deadline - Instant::now()).min(Duration::from_millis(100)));
    }
    !cancelled.load(Ordering::Relaxed)
}

fn unix_timestamp_iso8601(timestamp: i64) -> Option<String> {
    if timestamp < 0 {
        return None;
    }
    let days = timestamp.div_euclid(86_400);
    let seconds = timestamp.rem_euclid(86_400);
    let z = days + 719_468;
    let era = if z >= 0 { z } else { z - 146_096 } / 146_097;
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1_460 + doe / 36_524 - doe / 146_096) / 365;
    let year = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let day = doy - (153 * mp + 2) / 5 + 1;
    let month = mp + if mp < 10 { 3 } else { -9 };
    let year = year + i64::from(month <= 2);
    Some(format!(
        "{year:04}-{month:02}-{day:02}T{:02}:{:02}:{:02}+00:00",
        seconds / 3600,
        (seconds % 3600) / 60,
        seconds % 60
    ))
}

fn required_string<'a>(args: &'a Value, key: &str) -> AppResult<&'a str> {
    args.get(key)
        .and_then(Value::as_str)
        .filter(|value| !value.is_empty())
        .ok_or_else(|| format!("Missing required argument: {key}"))
}

fn generated_id() -> String {
    let sequence = GENERATED_ID.fetch_add(1, Ordering::Relaxed);
    let millis = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis();
    format!("virustotal-{millis}-{sequence}")
}

const SCAN_RUNNING: u8 = 0;
const SCAN_CANCELLED: u8 = 1;
const SCAN_FINISHED: u8 = 2;
/// How long a cancel for a scan id that has not registered yet, or the outcome
/// of an ended scan, is remembered.
const SCAN_MEMORY_TTL: Duration = Duration::from_secs(60);
/// Upper bound for each remembered list; the oldest entry is dropped first.
const SCAN_MEMORY_LIMIT: usize = 32;

/// Whether one scan ended as finished or cancelled. Finishing and cancelling
/// both go through the same compare-exchange, so exactly one of them wins.
struct ScanOutcome {
    state: AtomicU8,
    cancelled: Arc<AtomicBool>,
}

impl ScanOutcome {
    /// Returns true when the scan is (now) cancelled, false when it already finished.
    fn cancel(&self) -> bool {
        match self.state.compare_exchange(
            SCAN_RUNNING,
            SCAN_CANCELLED,
            Ordering::AcqRel,
            Ordering::Acquire,
        ) {
            Ok(_) | Err(SCAN_CANCELLED) => {
                self.cancelled.store(true, Ordering::Release);
                true
            }
            Err(_) => false,
        }
    }

    /// Returns true when the scan finished normally, false when it was cancelled.
    fn finish(&self) -> bool {
        // Shutdown and SIGINT set the job flag without going through `cancel`.
        if self.cancelled.load(Ordering::Acquire) {
            let _ = self.state.compare_exchange(
                SCAN_RUNNING,
                SCAN_CANCELLED,
                Ordering::AcqRel,
                Ordering::Acquire,
            );
            return false;
        }
        self.state
            .compare_exchange(
                SCAN_RUNNING,
                SCAN_FINISHED,
                Ordering::AcqRel,
                Ordering::Acquire,
            )
            .is_ok()
    }
}

/// VirusTotal scans by id. Cancels that arrive before a scan registered are
/// kept here, so other job types registered through `Context::job` never see them.
#[derive(Default)]
struct VtScans {
    inner: Mutex<VtScansInner>,
}

#[derive(Default)]
struct VtScansInner {
    running: HashMap<String, Arc<ScanOutcome>>,
    deferred: Vec<(String, Instant)>,
    ended: Vec<(String, Arc<ScanOutcome>, Instant)>,
}

impl VtScansInner {
    fn expire(&mut self) {
        self.deferred
            .retain(|(_, at)| at.elapsed() < SCAN_MEMORY_TTL);
        self.ended
            .retain(|(_, _, at)| at.elapsed() < SCAN_MEMORY_TTL);
    }
}

/// A registered VirusTotal scan. Dropping it unregisters the scan and its job.
struct VtScan {
    scans: Arc<VtScans>,
    id: String,
    outcome: Arc<ScanOutcome>,
    job: crate::common::Job,
}

impl Drop for VtScan {
    fn drop(&mut self) {
        if let Ok(mut inner) = self.scans.inner.lock() {
            inner.running.remove(&self.id);
            inner.expire();
            if inner.ended.len() >= SCAN_MEMORY_LIMIT {
                inner.ended.remove(0);
            }
            inner
                .ended
                .push((self.id.clone(), Arc::clone(&self.outcome), Instant::now()));
        }
    }
}

fn register_scan(ctx: &Context, id: &str) -> AppResult<VtScan> {
    let scans = ctx.shared_state(VtScans::default)?;
    let mut inner = scans
        .inner
        .lock()
        .map_err(|_| "VirusTotal scan registry lock is poisoned".to_owned())?;
    let job = ctx.job(id)?;
    let outcome = Arc::new(ScanOutcome {
        state: AtomicU8::new(SCAN_RUNNING),
        cancelled: Arc::clone(&job.cancelled),
    });
    inner.expire();
    inner.ended.retain(|(ended, _, _)| ended != id);
    if let Some(index) = inner.deferred.iter().position(|(pending, _)| pending == id) {
        inner.deferred.remove(index);
        outcome.cancel();
    }
    inner.running.insert(id.to_owned(), Arc::clone(&outcome));
    drop(inner);
    Ok(VtScan {
        scans,
        id: id.to_owned(),
        outcome,
        job,
    })
}

/// Cancels a VirusTotal scan. Returns false when the scan already finished;
/// a cancel for an id that has not registered yet is remembered for a minute.
fn cancel_scan(ctx: &Context, id: &str) -> AppResult<bool> {
    let scans = ctx.shared_state(VtScans::default)?;
    let mut inner = scans
        .inner
        .lock()
        .map_err(|_| "VirusTotal scan registry lock is poisoned".to_owned())?;
    if let Some(outcome) = inner.running.get(id) {
        return Ok(outcome.cancel());
    }
    inner.expire();
    if let Some((_, outcome, _)) = inner.ended.iter().find(|(ended, _, _)| ended == id) {
        return Ok(outcome.cancel());
    }
    if !inner.deferred.iter().any(|(pending, _)| pending == id) {
        if inner.deferred.len() >= SCAN_MEMORY_LIMIT {
            inner.deferred.remove(0);
        }
        inner.deferred.push((id.to_owned(), Instant::now()));
    }
    Ok(true)
}

/// Records a finished scan and announces it, unless it was cancelled.
///
/// Finishing and cancelling race through one compare-exchange: a response
/// that arrives after a successful cancel is reported as "Scan cancelled" and
/// emits no `virustotal-complete`; a cancel after the scan finished reports
/// `cancelled: false`.
fn finish_scan(
    ctx: &Context,
    id: &str,
    path: &str,
    outcome: &ScanOutcome,
    mut result: VTScanResult,
) -> AppResult<Value> {
    let finished = outcome.finish();
    if !finished {
        let file_path = if result.file_path.is_empty() {
            path.to_owned()
        } else {
            result.file_path.clone()
        };
        result = VTScanResult::error(file_path, result.sha256.clone(), "Scan cancelled");
    }
    localize_result(ctx, &mut result);
    save_log(ctx, &result);
    let result_value =
        serde_json::to_value(&result).map_err(|_| "Unable to serialize VirusTotal result")?;
    if finished {
        ctx.emit(
            "virustotal-complete",
            json!({"id": id, "result": result_value.clone()}),
        );
    }
    Ok(result_value)
}

/// Maximum files checked by the opt-in automatic hash lookup after a scan.
/// The scan profile can lower this further through MaxFiles. The cap keeps the
/// free-tier daily quota usable for manual lookups while covering large scans.
const VT_AUTO_HASH_MAX_FILES: usize = 100;
/// Maximum single file hashed by the automatic lookup (avoids expensive hashes).
const VT_AUTO_HASH_MAX_BYTES: u64 = 100 * 1024 * 1024;
/// Maximum total bytes hashed by one automatic pass.
const VT_AUTO_HASH_MAX_TOTAL_BYTES: u64 = 512 * 1024 * 1024;
const AUTO_HASH_ACTIVE_TTL: Duration = Duration::from_secs(24 * 60 * 60);
const AUTO_HASH_COMPLETED_TTL: Duration = Duration::from_secs(10 * 60);
const AUTO_HASH_COMPLETED_LIMIT: usize = 64;

/// Tracks automatic passes by scan id so the scanner-scheduled worker and the
/// frontend compatibility call never hash the same scan twice.
struct AutoHashRegistry {
    inner: Mutex<AutoHashRegistryInner>,
    finished: Condvar,
}

impl Default for AutoHashRegistry {
    fn default() -> Self {
        Self {
            inner: Mutex::new(AutoHashRegistryInner::default()),
            finished: Condvar::new(),
        }
    }
}

#[derive(Default)]
struct AutoHashRegistryInner {
    active: HashMap<String, Instant>,
    completed: Vec<(String, Value, Instant)>,
}

impl AutoHashRegistryInner {
    fn expire(&mut self) {
        let now = Instant::now();
        self.active
            .retain(|_, at| now.duration_since(*at) < AUTO_HASH_ACTIVE_TTL);
        self.completed
            .retain(|(_, _, at)| now.duration_since(*at) < AUTO_HASH_COMPLETED_TTL);
    }

    fn cached(&self, id: &str) -> Option<Value> {
        self.completed
            .iter()
            .find(|(ended, _, _)| ended == id)
            .map(|(_, response, _)| response.clone())
    }

    fn finish(&mut self, id: &str, response: Value) {
        self.active.remove(id);
        self.expire();
        if let Some(index) = self.completed.iter().position(|(ended, _, _)| ended == id) {
            self.completed.remove(index);
        }
        if self.completed.len() >= AUTO_HASH_COMPLETED_LIMIT {
            self.completed.remove(0);
        }
        self.completed
            .push((id.to_owned(), response, Instant::now()));
    }
}

fn auto_hash_registry(ctx: &Context) -> AppResult<Arc<AutoHashRegistry>> {
    ctx.shared_state(AutoHashRegistry::default)
}

fn record_auto_hash_result(registry: &AutoHashRegistry, id: &str, response: Value) {
    if let Ok(mut inner) = registry.inner.lock() {
        inner.finish(id, response);
    }
    registry.finished.notify_all();
}

/// Waits for a scheduled automatic hash pass to finish and returns its settled
/// response when one was recorded. Every scan path shares this wait (the
/// scanner before `scan-complete`, and headless CLI/scheduled callers are
/// idempotent): without it, process exit or a scan-complete event could race
/// ahead of the worker and drop or misreport the automatic verdict.
pub(crate) fn wait_for_auto_hash(ctx: &Context, scan_id: &str) -> Option<Value> {
    let Ok(registry) = auto_hash_registry(ctx) else {
        return None;
    };
    let Ok(mut inner) = registry.inner.lock() else {
        return None;
    };
    let deadline = Instant::now() + Duration::from_secs(30 * 60);
    while inner.active.contains_key(scan_id) {
        if Instant::now() >= deadline {
            let _ = crate::logs::write_debug(
                ctx,
                "WARNING",
                "virustotal",
                &format!("automatic hash check timed out waiting for scan_id={scan_id}"),
            );
            break;
        }
        let Ok((guard, _)) = registry
            .finished
            .wait_timeout(inner, Duration::from_millis(250))
        else {
            return None;
        };
        inner = guard;
    }
    inner.cached(scan_id)
}

/// True when an automatic hash pass reported at least one VirusTotal detection.
pub(crate) fn auto_hash_reported_detections(response: &Value) -> bool {
    response
        .get("results")
        .and_then(Value::as_array)
        .map(|results| {
            results.iter().any(|result| {
                result.get("status").and_then(Value::as_str) == Some("detected")
                    || result
                        .get("detections")
                        .and_then(Value::as_u64)
                        .unwrap_or(0)
                        > 0
            })
        })
        .unwrap_or(false)
}

fn auto_hash_scan_id(args: &Value) -> AppResult<Option<String>> {
    match args.get("scan_id") {
        None | Some(Value::Null) => Ok(None),
        Some(Value::String(id))
            if !id.is_empty()
                && id.len() <= 128
                && id
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || byte == b'_' || byte == b'-') =>
        {
            Ok(Some(id.clone()))
        }
        Some(_) => Err("Invalid scan_id argument".into()),
    }
}

struct AutoHashResponse<'a> {
    enabled: bool,
    skipped: bool,
    reason: Option<&'a str>,
    scan_id: Option<&'a str>,
    checked: usize,
    eligible_files: usize,
    skipped_reasons: &'a BTreeMap<&'static str, u64>,
    truncated: bool,
    cancelled: bool,
    results: Vec<Value>,
}

fn auto_hash_response(outcome: AutoHashResponse<'_>) -> Value {
    let AutoHashResponse {
        enabled,
        skipped,
        reason,
        scan_id,
        checked,
        eligible_files,
        skipped_reasons,
        truncated,
        cancelled,
        results,
    } = outcome;
    let skipped_files: u64 = skipped_reasons.values().copied().sum();
    let mut response = json!({
        "enabled": enabled,
        "skipped": skipped,
        "checked": checked,
        "eligible_files": eligible_files,
        "skipped_files": skipped_files,
        "skipped_reasons": skipped_reasons,
        "truncated": truncated,
        "cancelled": cancelled,
        "results": results,
    });
    if let Some(reason) = reason {
        response["reason"] = json!(reason);
    }
    if let Some(scan_id) = scan_id {
        response["scan_id"] = json!(scan_id);
    }
    response
}

fn auto_hash_skip_response(enabled: bool, reason: &'static str, scan_id: Option<&str>) -> Value {
    let skipped_reasons = BTreeMap::new();
    auto_hash_response(AutoHashResponse {
        enabled,
        skipped: true,
        reason: Some(reason),
        scan_id,
        checked: 0,
        eligible_files: 0,
        skipped_reasons: &skipped_reasons,
        truncated: false,
        cancelled: false,
        results: Vec::new(),
    })
}

fn auto_hash_already_scheduled(scan_id: &str) -> Value {
    auto_hash_skip_response(true, "already_scheduled", Some(scan_id))
}

fn auto_hash_error_response(scan_id: Option<&str>, error: &str) -> Value {
    let mut response = auto_hash_skip_response(true, "error", scan_id);
    response["error"] = json!(error);
    response
}

fn record_auto_skip(reasons: &mut BTreeMap<&'static str, u64>, reason: &'static str) {
    let entry = reasons.entry(reason).or_default();
    *entry = entry.saturating_add(1);
}

/// Intermediate result of hashing one automatic candidate on the producer
/// thread. The API phase consumes these in candidate order so result and log
/// ordering stays identical to the sequential implementation.
enum AutoHashCandidateOutcome {
    Hashed { wire_path: String, sha256: String },
    Skipped(&'static str),
    Cancelled,
}

fn auto_hash_progress_payload(
    scan_id: Option<&str>,
    checked: usize,
    eligible_files: usize,
    skipped_reasons: &BTreeMap<&'static str, u64>,
    truncated: bool,
) -> Value {
    let mut response = auto_hash_response(AutoHashResponse {
        enabled: true,
        skipped: false,
        reason: None,
        scan_id,
        checked,
        eligible_files,
        skipped_reasons,
        truncated,
        cancelled: false,
        results: Vec::new(),
    });
    response["pending"] = json!(true);
    response
}

fn auto_hash_open_reason(message: &str) -> &'static str {
    match message {
        "File not found" => "missing",
        "Path is not a regular file" => "not_regular",
        _ => "unreadable",
    }
}

/// Runs the opt-in adaptive hash lookup. It computes SHA-256 locally and calls
/// only the read-only hash endpoint: file contents are never uploaded.
fn auto_hash_check_inner(
    ctx: &Context,
    args: &Value,
    cancelled: &AtomicBool,
    scan_id: Option<&str>,
    client_override: Option<VirusTotalClient>,
) -> AppResult<Value> {
    let enabled = ctx
        .settings()?
        .get("virustotal_auto_hash_check")
        .and_then(Value::as_bool)
        .unwrap_or(false);
    if !enabled {
        return Ok(auto_hash_skip_response(false, "disabled", scan_id));
    }
    let client = match client_override {
        Some(client) => client,
        None => {
            let key = match CredentialStore::new(ctx).get(Account::VirusTotalApiKey) {
                Ok(Some(key)) => key,
                Ok(None) => {
                    let _ = crate::logs::write_debug(
                        ctx,
                        "WARNING",
                        "virustotal",
                        &format!(
                            "automatic hash check skipped: no VirusTotal API key (scan_id={})",
                            scan_id.unwrap_or("none")
                        ),
                    );
                    return Ok(auto_hash_skip_response(true, "no_key", scan_id));
                }
                Err(error) => {
                    let _ = crate::logs::write_debug(
                        ctx,
                        "WARNING",
                        "virustotal",
                        &format!(
                            "automatic hash check skipped: system keyring unavailable (scan_id={}): {error}",
                            scan_id.unwrap_or("none")
                        ),
                    );
                    let mut response = auto_hash_skip_response(true, "key_unavailable", scan_id);
                    response["error"] = json!(error);
                    return Ok(response);
                }
            };
            VirusTotalClient::new_for_context(ctx, &key)?
        }
    };
    let paths: Vec<String> =
        serde_json::from_value(args.get("paths").cloned().unwrap_or_else(|| json!([])))
            .map_err(|_| "Automatic hash check paths are invalid")?;
    let paths: Vec<String> = paths.into_iter().filter(|path| !path.is_empty()).collect();
    if paths.is_empty() {
        let _ = crate::logs::write_debug(
            ctx,
            "INFO",
            "virustotal",
            &format!(
                "automatic hash check skipped: no scan paths (scan_id={})",
                scan_id.unwrap_or("none")
            ),
        );
        return Ok(auto_hash_skip_response(true, "no_paths", scan_id));
    }
    let recursive = args
        .get("recursive")
        .and_then(Value::as_bool)
        .unwrap_or(true);
    let profile_id = args
        .get("profile_id")
        .and_then(Value::as_str)
        .filter(|value| !value.is_empty());
    let profile_name = args
        .get("profile_name")
        .and_then(Value::as_str)
        .filter(|value| !value.is_empty());
    let exclusions = args.get("exclusions");
    let selection = crate::scanner::select_auto_hash_candidates(
        ctx,
        &paths,
        recursive,
        crate::scanner::AutoHashProfile {
            id: profile_id,
            name: profile_name,
            exclusions,
        },
        crate::scanner::AutoHashLimits {
            max_files: VT_AUTO_HASH_MAX_FILES,
            max_file_bytes: VT_AUTO_HASH_MAX_BYTES,
            max_total_bytes: VT_AUTO_HASH_MAX_TOTAL_BYTES,
        },
        cancelled,
    )?;
    let eligible_files = selection.candidates.len();
    let skipped_before_start: u64 = selection.skipped_reasons.values().copied().sum();
    let mut skipped_reasons = selection.skipped_reasons.clone();
    let mut is_cancelled = selection.cancelled || cancelled.load(Ordering::Acquire);
    if is_cancelled {
        let _ = crate::logs::write_debug(
            ctx,
            "INFO",
            "virustotal",
            &format!(
                "automatic hash check cancelled before lookups: scan_id={} eligible={eligible_files} skipped={skipped_before_start}",
                scan_id.unwrap_or("none")
            ),
        );
        let mut response = auto_hash_response(AutoHashResponse {
            enabled: true,
            skipped: true,
            reason: Some("cancelled"),
            scan_id,
            checked: 0,
            eligible_files,
            skipped_reasons: &skipped_reasons,
            truncated: selection.truncated,
            cancelled: true,
            results: Vec::new(),
        });
        response["skipped"] = json!(true);
        return Ok(response);
    }
    if eligible_files > 0 {
        let _ = crate::logs::write_debug(
            ctx,
            "INFO",
            "virustotal",
            &format!(
                "automatic hash check started: scan_id={} eligible={eligible_files} skipped={skipped_before_start} truncated={} targets={}",
                scan_id.unwrap_or("none"),
                selection.truncated,
                paths.len()
            ),
        );
        let start = auto_hash_response(AutoHashResponse {
            enabled: true,
            skipped: false,
            reason: None,
            scan_id,
            checked: 0,
            eligible_files,
            skipped_reasons: &skipped_reasons,
            truncated: selection.truncated,
            cancelled: false,
            results: Vec::new(),
        });
        ctx.emit("virustotal-auto-start", start);
    }

    let mut results = Vec::new();
    let mut checked = 0usize;
    let mut clean = 0usize;
    let mut detected = 0usize;
    let mut errors = 0usize;
    let mut hash_cache: HashMap<String, VTScanResult> = HashMap::new();
    // Hash files on a producer thread while the rate-limited API phase looks
    // up earlier files. Hashing overlaps the per-minute wait instead of adding
    // to it, and results still arrive in the exact candidate order. Identical
    // contents within one pass reuse the first lookup instead of spending
    // another request against the user's quota.
    let candidates = &selection.candidates;
    let max_file_bytes = selection.max_file_bytes;
    let (sender, receiver) = std::sync::mpsc::channel::<AutoHashCandidateOutcome>();
    std::thread::scope(|scope| {
        scope.spawn(move || {
            for candidate in candidates {
                if cancelled.load(Ordering::Acquire) {
                    let _ = sender.send(AutoHashCandidateOutcome::Cancelled);
                    return;
                }
                let wire_path = path_to_wire(&candidate.path);
                let pinned =
                    match PinnedFile::open_with_follow(&candidate.path, candidate.follow_symlink) {
                        Ok(pinned) => pinned,
                        Err(message) => {
                            let _ = sender.send(AutoHashCandidateOutcome::Skipped(
                                auto_hash_open_reason(message),
                            ));
                            continue;
                        }
                    };
                if (candidate.device != 0 || candidate.inode != 0)
                    && (pinned.identity.device != candidate.device
                        || pinned.identity.inode != candidate.inode)
                {
                    let _ = sender.send(AutoHashCandidateOutcome::Skipped("changed"));
                    continue;
                }
                if pinned.identity.size == 0 {
                    let _ = sender.send(AutoHashCandidateOutcome::Skipped("empty"));
                    continue;
                }
                if pinned.identity.size > max_file_bytes {
                    let _ = sender.send(AutoHashCandidateOutcome::Skipped("too_large"));
                    continue;
                }
                let sha256 = match pinned.calculate_sha256(cancelled, None) {
                    Ok(hash) if pinned.unchanged() => hash,
                    Ok(_) => {
                        let _ = sender.send(AutoHashCandidateOutcome::Skipped("changed"));
                        continue;
                    }
                    Err(message) if message == "Scan cancelled" => {
                        let _ = sender.send(AutoHashCandidateOutcome::Cancelled);
                        return;
                    }
                    Err(_) => {
                        let _ = sender.send(AutoHashCandidateOutcome::Skipped("unreadable"));
                        continue;
                    }
                };
                if sender
                    .send(AutoHashCandidateOutcome::Hashed { wire_path, sha256 })
                    .is_err()
                {
                    return;
                }
            }
        });
        for outcome in receiver {
            if is_cancelled || cancelled.load(Ordering::Acquire) {
                is_cancelled = true;
                break;
            }
            let (wire_path, sha256) = match outcome {
                AutoHashCandidateOutcome::Hashed { wire_path, sha256 } => (wire_path, sha256),
                AutoHashCandidateOutcome::Skipped(reason) => {
                    record_auto_skip(&mut skipped_reasons, reason);
                    continue;
                }
                AutoHashCandidateOutcome::Cancelled => {
                    is_cancelled = true;
                    break;
                }
            };
            let mut result = if let Some(cached) = hash_cache.get(&sha256) {
                let mut reused = cached.clone();
                reused.file_path = wire_path;
                reused
            } else {
                let mut fresh = client.check_file_hash(&sha256, cancelled);
                fresh.file_path = wire_path;
                if !matches!(
                    fresh.status,
                    VTScanStatus::Error | VTScanStatus::RateLimited
                ) {
                    hash_cache.insert(sha256, fresh.clone());
                }
                fresh
            };
            checked += 1;
            localize_result(ctx, &mut result);
            match result.status {
                VTScanStatus::Clean => clean += 1,
                VTScanStatus::Detected => detected += 1,
                VTScanStatus::Error | VTScanStatus::RateLimited | VTScanStatus::FileTooLarge => {
                    errors += 1;
                }
                VTScanStatus::Pending | VTScanStatus::NotFound => {}
            }
            save_log(ctx, &result);
            if let Ok(value) = serde_json::to_value(&result) {
                results.push(value);
            }
            let progress = auto_hash_progress_payload(
                scan_id,
                checked,
                eligible_files,
                &skipped_reasons,
                selection.truncated,
            );
            ctx.emit("virustotal-auto-progress", progress);
            if is_cancelled || cancelled.load(Ordering::Acquire) {
                is_cancelled = true;
                break;
            }
        }
    });
    is_cancelled = is_cancelled || cancelled.load(Ordering::Acquire);
    let no_results = checked == 0 && is_cancelled;
    let mut response = auto_hash_response(AutoHashResponse {
        enabled: true,
        skipped: no_results,
        reason: no_results.then_some("cancelled"),
        scan_id,
        checked,
        eligible_files,
        skipped_reasons: &skipped_reasons,
        truncated: selection.truncated,
        cancelled: is_cancelled,
        results,
    });
    if is_cancelled && checked > 0 {
        response["skipped"] = json!(false);
    }
    let _ = crate::logs::write_debug(
        ctx,
        "INFO",
        "virustotal",
        &format!(
            "automatic hash check finished: scan_id={} checked={checked} eligible={eligible_files} skipped={} clean={clean} detected={detected} errors={errors} truncated={} cancelled={is_cancelled}",
            scan_id.unwrap_or("none"),
            response["skipped_files"].as_u64().unwrap_or_default(),
            selection.truncated
        ),
    );
    Ok(response)
}

/// Opt-in post-scan hash lookup. It never uploads a file: it computes SHA-256
/// locally and asks VirusTotal only for an existing report. Both the opt-in
/// setting and a configured key are required; everything else is skipped.
fn auto_hash_check(ctx: &Context, args: &Value) -> AppResult<Value> {
    let scan_id = auto_hash_scan_id(args)?;
    let registry = if scan_id.is_some() {
        Some(auto_hash_registry(ctx)?)
    } else {
        None
    };
    if let (Some(id), Some(registry)) = (&scan_id, &registry) {
        let mut inner = registry
            .inner
            .lock()
            .map_err(|_| "Automatic hash check registry lock is poisoned".to_owned())?;
        inner.expire();
        if inner.active.contains_key(id) {
            return Ok(auto_hash_already_scheduled(id));
        }
        if let Some(response) = inner.cached(id) {
            return Ok(response);
        }
        inner.active.insert(id.clone(), Instant::now());
    }
    let cancelled = AtomicBool::new(false);
    let result = auto_hash_check_inner(ctx, args, &cancelled, scan_id.as_deref(), None);
    if let (Some(id), Some(registry)) = (&scan_id, &registry) {
        match &result {
            Ok(response) => record_auto_hash_result(registry, id, response.clone()),
            Err(_) => {
                if let Ok(mut inner) = registry.inner.lock() {
                    inner.active.remove(id);
                }
                registry.finished.notify_all();
            }
        }
    }
    match result {
        Ok(response) => {
            ctx.emit("virustotal-auto-complete", response.clone());
            Ok(response)
        }
        Err(error) => Err(error),
    }
}

/// Schedules the same adaptive hash pass for any completed scan path (UI, CLI,
/// scheduled, device). It registers the scan id synchronously before the worker
/// starts so a duplicate frontend compatibility call is harmless.
#[allow(clippy::too_many_arguments)]
pub(crate) fn schedule_auto_hash_after_scan(
    ctx: &Context,
    scan_id: &str,
    paths: Vec<String>,
    recursive: bool,
    profile_id: Option<String>,
    profile_name: Option<String>,
    exclusions: Option<Value>,
    cancel: Arc<AtomicBool>,
) {
    let enabled = ctx
        .settings()
        .ok()
        .and_then(|settings| settings.get("virustotal_auto_hash_check").cloned())
        .and_then(|value| value.as_bool())
        .unwrap_or(false);
    if !enabled || scan_id.is_empty() {
        return;
    }
    let Ok(registry) = auto_hash_registry(ctx) else {
        return;
    };
    {
        let Ok(mut inner) = registry.inner.lock() else {
            return;
        };
        inner.expire();
        if inner.active.contains_key(scan_id) || inner.cached(scan_id).is_some() {
            return;
        }
        inner.active.insert(scan_id.to_owned(), Instant::now());
    }
    let path_count = paths.len();
    let mut args = json!({
        "scan_id": scan_id,
        "paths": paths,
        "recursive": recursive,
    });
    if let Some(profile_id) = profile_id {
        args["profile_id"] = json!(profile_id);
    }
    if let Some(profile_name) = profile_name {
        args["profile_name"] = json!(profile_name);
    }
    if let Some(exclusions) = exclusions {
        args["exclusions"] = exclusions;
    }
    let worker_ctx = ctx.clone();
    let worker_id = scan_id.to_owned();
    let spawn = thread::Builder::new()
        .name("vt-auto-hash".into())
        .spawn(move || {
            let result = auto_hash_check_inner(&worker_ctx, &args, &cancel, Some(&worker_id), None);
            let response = match result {
                Ok(response) => response,
                Err(error) => {
                    let _ = crate::logs::write_debug(
                        &worker_ctx,
                        "ERROR",
                        "virustotal",
                        &format!("automatic hash check failed: scan_id={worker_id}: {error}"),
                    );
                    auto_hash_error_response(Some(&worker_id), &error)
                }
            };
            // Announce completion before releasing the waiter so a completed
            // scan always publishes its hash summary before scan-complete.
            worker_ctx.emit("virustotal-auto-complete", response.clone());
            if let Ok(registry) = auto_hash_registry(&worker_ctx) {
                record_auto_hash_result(&registry, &worker_id, response);
            }
        });
    match spawn {
        Ok(_) => {
            let _ = crate::logs::write_debug(
                ctx,
                "INFO",
                "virustotal",
                &format!(
                    "automatic hash check scheduled: scan_id={scan_id} targets={path_count} recursive={recursive}"
                ),
            );
        }
        Err(error) => {
            if let Ok(mut inner) = registry.inner.lock() {
                inner.active.remove(scan_id);
            }
            registry.finished.notify_all();
            let _ = crate::logs::write_debug(
                ctx,
                "WARNING",
                "virustotal",
                &format!("automatic hash check could not start: {error}"),
            );
        }
    }
}

/// Dispatches only the VirusTotal UI operation contract. It intentionally
/// returns the full report to the caller but never a credential.
pub fn dispatch(ctx: &Context, action: &str, args: Value) -> AppResult<Value> {
    match action {
        "auto_hash_check" => auto_hash_check(ctx, &args),
        "folder_preview" => {
            let path = required_string(&args, "path")?;
            serde_json::to_value(preview_folder(path)?)
                .map_err(|_| "Unable to serialize VirusTotal folder preview".into())
        }
        "key_status" => {
            let info = CredentialStore::new(ctx).status(Account::VirusTotalApiKey)?;
            serde_json::to_value(info).map_err(|_| "Unable to serialize key status".into())
        }
        "key_save" => {
            let key = required_string(&args, "key")?;
            let store = CredentialStore::new(ctx);
            let write = store.set(Account::VirusTotalApiKey, key)?;
            let info = store.status(Account::VirusTotalApiKey)?;
            Ok(json!({
                "present": info.present,
                "backend": info.backend,
                "status": info.status,
                "masked": info.masked,
                "message": write.warning.unwrap_or_else(|| {
                    tr(
                        ctx,
                        // Translators: Keep `API` unchanged as the abbreviation for application programming interface.
                        "API key saved",
                    )
                }),
            }))
        }
        "key_delete" => {
            let store = CredentialStore::new(ctx);
            let deleted = store.delete(Account::VirusTotalApiKey)?;
            let info = store.status(Account::VirusTotalApiKey)?;
            let message = if deleted {
                tr(ctx, "API key deleted")
            } else if info.status == crate::credentials::CredentialStatus::Locked {
                tr(ctx, "System keyring is locked; no keyring item was deleted")
            } else {
                tr(ctx, "No API key was configured")
            };
            Ok(json!({
                "present": info.present,
                "backend": info.backend,
                "status": info.status,
                "masked": info.masked,
                "message": message,
            }))
        }
        "scan" => {
            let path = required_string(&args, "path")?;
            // Uploading file contents is only allowed after the user reviewed
            // the file: the caller must send allow_upload plus the SHA-256 that
            // was shown, and a changed file is refused instead of uploaded.
            let allow_upload = match args.get("allow_upload") {
                None => false,
                Some(Value::Bool(value)) => *value,
                Some(_) => return Err("Invalid allow_upload argument".into()),
            };
            let expected_sha256 = match (allow_upload, args.get("expected_sha256")) {
                (false, None) => None,
                (true, Some(Value::String(hash)))
                    if hash.len() == 64 && hash.bytes().all(|byte| byte.is_ascii_hexdigit()) =>
                {
                    Some(hash.as_str())
                }
                _ => return Err("Invalid expected_sha256 argument".into()),
            };
            let id = args
                .get("id")
                .and_then(Value::as_str)
                .filter(|id| !id.is_empty())
                .map(str::to_owned)
                .unwrap_or_else(generated_id);
            let scan = register_scan(ctx, &id)?;
            let key = CredentialStore::new(ctx).get(Account::VirusTotalApiKey)?;
            let result = match key {
                Some(key) => {
                    let event_ctx = ctx.clone();
                    let event_id = id.clone();
                    let progress: ProgressCallback = Arc::new(move |progress| {
                        if let Ok(data) = serde_json::to_value(progress) {
                            event_ctx.emit(
                                "virustotal-progress",
                                json!({"id": event_id, "progress": data}),
                            );
                        }
                    });
                    let client = VirusTotalClient::new_for_context(ctx, &key)?;
                    match expected_sha256 {
                        Some(hash) => client.scan_file_with_upload_and_progress(
                            path,
                            hash,
                            &scan.job.cancelled,
                            progress,
                        ),
                        None => client.scan_file_with_progress(path, &scan.job.cancelled, progress),
                    }
                }
                None => VTScanResult::error(path, "", "API key not configured"),
            };
            finish_scan(ctx, &id, path, &scan.outcome, result)
        }
        "folder_scan" => {
            let path = required_string(&args, "path")?;
            let supplied_files: Vec<VTFolderFile> = serde_json::from_value(
                args.get("files")
                    .cloned()
                    .ok_or("Folder preview is required")?,
            )
            .map_err(|_| "Folder preview is invalid")?;
            let preview = preview_folder(path)?;
            if supplied_files.is_empty() || supplied_files != preview.files {
                return Err("Folder contents changed; review the preview again".into());
            }
            let id = args
                .get("id")
                .and_then(Value::as_str)
                .filter(|id| !id.is_empty())
                .map(str::to_owned)
                .unwrap_or_else(generated_id);
            let scan = register_scan(ctx, &id)?;
            let key = CredentialStore::new(ctx)
                .get(Account::VirusTotalApiKey)?
                .ok_or("Configure a VirusTotal API key before scanning this folder")?;
            let client = VirusTotalClient::new_for_context(ctx, &key)?;
            let total = preview.files.len();
            let mut results = Vec::with_capacity(total);
            for (index, file) in preview.files.iter().enumerate() {
                if scan.job.cancelled.load(Ordering::Relaxed) {
                    break;
                }
                let event_ctx = ctx.clone();
                let event_id = id.clone();
                let file_path = file.path.clone();
                let progress: ProgressCallback = Arc::new(move |progress| {
                    if let Ok(data) = serde_json::to_value(progress) {
                        event_ctx.emit(
                            "virustotal-progress",
                            json!({
                                "id": event_id,
                                "folder_index": index + 1,
                                "folder_total": total,
                                "file_path": file_path,
                                "progress": data,
                            }),
                        );
                    }
                });
                let mut result = client.scan_file_with_expected_identity(
                    &file.path,
                    &scan.job.cancelled,
                    progress,
                    Some(file.identity),
                );
                localize_result(ctx, &mut result);
                save_log(ctx, &result);
                results.push(result);
            }
            let result_value = serde_json::to_value(&results)
                .map_err(|_| "Unable to serialize VirusTotal folder results")?;
            let cancelled = !scan.outcome.finish();
            let response = json!({
                "folder_path": preview.folder_path,
                "total_files": total,
                "scanned_files": results.len(),
                "skipped_entries": preview.skipped_entries,
                "cancelled": cancelled,
                "results": result_value,
            });
            ctx.emit(
                "virustotal-folder-complete",
                json!({"id": id, "result": response.clone()}),
            );
            Ok(response)
        }
        "url_scan" => {
            let url = required_string(&args, "url")?;
            let id = args
                .get("id")
                .and_then(Value::as_str)
                .filter(|id| !id.is_empty())
                .map(str::to_owned)
                .unwrap_or_else(generated_id);
            let scan = register_scan(ctx, &id)?;
            let key = CredentialStore::new(ctx).get(Account::VirusTotalApiKey)?;
            let mut result = match key {
                Some(key) => {
                    VirusTotalClient::new_for_context(ctx, &key)?.scan_url(url, &scan.job.cancelled)
                }
                None => VTUrlScanResult::error(url, "API key not configured"),
            };
            let finished = scan.outcome.finish();
            if !finished {
                let mut cancelled = VTUrlScanResult::error(&result.url, "Scan cancelled");
                cancelled.analysis_id = result.analysis_id.take();
                cancelled.analysis_url = result.analysis_url.take();
                cancelled.duration = result.duration;
                result = cancelled;
            }
            if let Some(message) = result.error_message.take() {
                result.error_message = Some(localize_known(ctx, &message));
            }
            save_url_log(ctx, &result);
            let result_value = serde_json::to_value(&result)
                .map_err(|_| "Unable to serialize VirusTotal URL result")?;
            if finished {
                ctx.emit(
                    "virustotal-url-complete",
                    json!({"id": id, "result": result_value.clone()}),
                );
            }
            Ok(result_value)
        }
        "cancel" => {
            let id = required_string(&args, "id")?;
            Ok(json!({"cancelled": cancel_scan(ctx, id)?}))
        }
        "can_scan" => {
            // VirusTotal hashes and uploads one regular file; the Scan page asks
            // before it offers the action, so a folder never reaches `scan`.
            // The scan opens the file without following a final symlink, so the
            // answer looks at the link itself. `file` is true for a regular
            // file, false only for a confirmed folder, and null when the target
            // is something else or cannot be read.
            let path = required_string(&args, "path")?;
            let file_type = path_from_wire(path)
                .ok()
                .and_then(|path| std::fs::symlink_metadata(path).ok())
                .map(|metadata| metadata.file_type());
            let file = match file_type {
                Some(file_type) if file_type.is_file() => json!(true),
                Some(file_type) if file_type.is_dir() => json!(false),
                _ => Value::Null,
            };
            Ok(json!({"file": file}))
        }
        _ => Err(format!("Unknown virustotal action: {action}")),
    }
}

#[cfg(test)]
mod quota_tests {
    use super::*;
    use crate::common::{Context, Paths};
    use serde_json::json;
    use std::sync::atomic::{AtomicBool, Ordering};
    use tempfile::TempDir;

    struct TimeoutTransport;

    impl HttpTransport for TimeoutTransport {
        fn execute(&self, _request: HttpRequest) -> Result<HttpResponse, TransportError> {
            Err(TransportError::Timeout)
        }
    }

    fn quota_used(path: &Path) -> u64 {
        serde_json::from_slice::<DailyQuota>(&std::fs::read(path).expect("quota file"))
            .expect("valid quota")
            .minutes
            .iter()
            .fold(0, |total, (_, count)| total + count)
    }

    fn client(path: &Path, per_minute: usize, per_day: usize) -> VirusTotalClient {
        VirusTotalClient::with_test_transport(
            "key",
            "http://fake/api/v3",
            Arc::new(TimeoutTransport),
        )
        .unwrap()
        .with_rate_limits(
            VtRateLimits {
                per_minute,
                per_day,
            },
            Some(path.to_owned()),
        )
    }

    #[test]
    fn daily_quota_is_shared_and_exhausts() {
        let temp = TempDir::new().unwrap();
        let path = temp.path().join(DAILY_QUOTA_FILE);
        let now = SystemTime::now();
        assert!(daily_quota(&path, 2, now, true, &|| Ok(())).unwrap());
        assert!(daily_quota(&path, 2, now, true, &|| Ok(())).unwrap());
        assert!(!daily_quota(&path, 2, now, true, &|| Ok(())).unwrap());
        assert_eq!(quota_used(&path), 2);
    }

    #[test]
    fn corrupt_quota_file_is_treated_as_empty() {
        let temp = TempDir::new().unwrap();
        let path = temp.path().join(DAILY_QUOTA_FILE);
        std::fs::write(&path, b"not json").unwrap();
        let now = SystemTime::now();
        assert!(quota_allows(&path, 1, now, false).unwrap());
        assert!(daily_quota(&path, 1, now, true, &|| Ok(())).unwrap());
        assert_eq!(quota_used(&path), 1);
    }

    #[test]
    fn old_quota_buckets_expire() {
        let temp = TempDir::new().unwrap();
        let path = temp.path().join(DAILY_QUOTA_FILE);
        let minute = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs()
            / 60;
        let old = DailyQuota {
            minutes: vec![(minute - 1500, 3)],
        };
        std::fs::write(&path, serde_json::to_vec(&old).unwrap()).unwrap();
        assert!(quota_allows(&path, 1, SystemTime::now(), false).unwrap());
    }

    #[test]
    fn unreadable_quota_falls_back_to_memory() {
        let temp = TempDir::new().unwrap();
        let path = temp.path().join(DAILY_QUOTA_FILE);
        std::fs::create_dir(&path).unwrap();
        let client = client(&path, 0, 1);
        let cancelled = AtomicBool::new(false);
        client.wait_for_rate_limit(&cancelled).unwrap();
        assert!(matches!(
            client.wait_for_rate_limit(&cancelled),
            Err(RequestFailure::DailyLimit)
        ));
    }

    #[test]
    fn zero_limits_do_not_throttle() {
        let temp = TempDir::new().unwrap();
        let client = client(&temp.path().join(DAILY_QUOTA_FILE), 0, 0);
        let cancelled = AtomicBool::new(false);
        for _ in 0..20 {
            client.wait_for_rate_limit(&cancelled).unwrap();
        }
    }

    #[test]
    fn cancellation_while_waiting_for_the_quota_lock_books_nothing() {
        let temp = TempDir::new().unwrap();
        let path = temp.path().join(DAILY_QUOTA_FILE);
        std::fs::create_dir_all(path.parent().unwrap()).unwrap();
        let lock = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(path.with_file_name(DAILY_QUOTA_LOCK_FILE))
            .unwrap();
        fs2::FileExt::lock_exclusive(&lock).unwrap();
        let client = client(&path, 0, 1);
        let cancelled = Arc::new(AtomicBool::new(false));
        let flag = Arc::clone(&cancelled);
        let waiting = thread::spawn(move || client.wait_for_rate_limit(&flag));
        thread::sleep(Duration::from_millis(60));
        cancelled.store(true, Ordering::Relaxed);
        assert!(matches!(
            waiting.join().unwrap(),
            Err(RequestFailure::Cancelled)
        ));
        fs2::FileExt::unlock(&lock).unwrap();
        assert!(!path.exists());
    }

    #[test]
    fn pending_minute_slot_stays_booked_while_the_daily_count_waits() {
        let temp = TempDir::new().unwrap();
        let path = temp.path().join(DAILY_QUOTA_FILE);
        std::fs::create_dir_all(path.parent().unwrap()).unwrap();
        let lock = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(path.with_file_name(DAILY_QUOTA_LOCK_FILE))
            .unwrap();
        fs2::FileExt::lock_exclusive(&lock).unwrap();
        let limiter = Arc::new(RateLimiter::new());
        let waiting_client = VirusTotalClient::with_limiter(
            "key",
            "http://fake/api/v3",
            Arc::new(TimeoutTransport),
            Arc::clone(&limiter),
            false,
        )
        .unwrap()
        .with_rate_limits(
            VtRateLimits {
                per_minute: 1,
                per_day: 10,
            },
            Some(path.clone()),
        );
        let observer = VirusTotalClient::with_limiter(
            "key",
            "http://fake/api/v3",
            Arc::new(TimeoutTransport),
            Arc::clone(&limiter),
            false,
        )
        .unwrap();
        let cancelled = Arc::new(AtomicBool::new(false));
        let flag = Arc::clone(&cancelled);
        let waiting = thread::spawn(move || waiting_client.wait_for_rate_limit(&flag));
        let slot = loop {
            if let Some(slot) = observer
                .limiter
                .history
                .lock()
                .unwrap()
                .minute_requests
                .first()
                .copied()
            {
                break slot;
            }
            thread::sleep(Duration::from_millis(5));
        };
        assert!(slot > Instant::now() + Duration::from_secs(23 * 60 * 60));
        fs2::FileExt::unlock(&lock).unwrap();
        waiting.join().unwrap().unwrap();
        let booked = observer
            .limiter
            .history
            .lock()
            .unwrap()
            .minute_requests
            .first()
            .copied()
            .unwrap();
        assert!(booked <= Instant::now());
    }

    #[test]
    fn virustotal_history_keeps_the_file_name_and_hash_but_not_the_directory() {
        let temp = TempDir::new().unwrap();
        let ctx = Context::with_paths(Paths {
            home: temp.path().join("home"),
            config_dir: temp.path().join("config"),
            data_dir: temp.path().join("data"),
        })
        .expect("context");
        std::fs::create_dir_all(ctx.paths.data_dir.join("logs")).unwrap();
        let result = VTScanResult::empty(
            VTScanStatus::Clean,
            "file:///home/user/Downloads/setup.exe",
            "ab".repeat(32),
        );
        save_log(&ctx, &result);
        let listed = crate::logs::dispatch(&ctx, "list", json!({})).unwrap();
        let entries = listed.as_array().unwrap();
        assert_eq!(entries[0]["file_name"], "setup.exe");
        assert_eq!(entries[0]["sha256"], "ab".repeat(32));
        assert_eq!(entries[0]["path"], Value::Null);
        assert!(!listed.to_string().contains("Downloads"));
    }
}

#[cfg(test)]
mod credential_header_tests {
    use super::ReqwestTransport;
    use reqwest::header::HeaderValue;

    #[test]
    fn pasted_api_key_whitespace_does_not_reach_the_header() {
        let key = "a".repeat(64);
        let transport = ReqwestTransport::new(&format!("\n{}\r\n", key)).unwrap();
        assert_eq!(transport.api_key, HeaderValue::from_str(&key).unwrap());
    }
}

#[cfg(test)]
mod progress_reader_tests {
    use super::{ProgressReader, VTProgress};
    use std::fs::File;
    use std::io::Read;
    use std::sync::{Arc, Mutex};

    #[test]
    fn upload_reader_reports_real_bytes_read() {
        let file = tempfile::NamedTempFile::new().unwrap();
        std::fs::write(file.path(), vec![b'x'; 300 * 1024]).unwrap();
        let events = Arc::new(Mutex::new(Vec::<VTProgress>::new()));
        let captured = Arc::clone(&events);
        let mut reader = ProgressReader {
            file: File::open(file.path()).unwrap(),
            bytes_read: 0,
            last_reported: 0,
            total: 300 * 1024,
            progress: Some(Arc::new(move |event| captured.lock().unwrap().push(event))),
        };
        let mut contents = Vec::new();
        reader.read_to_end(&mut contents).unwrap();

        let events = events.lock().unwrap();
        assert_eq!(contents.len(), 300 * 1024);
        assert_eq!(events.last().unwrap().bytes_sent, 300 * 1024);
        assert_eq!(events.last().unwrap().bytes_total, 300 * 1024);
    }
}

#[cfg(test)]
mod cancel_tests {
    use super::*;
    use crate::common::path_to_wire;
    use crate::common::Paths;
    use std::sync::atomic::Ordering;
    use tempfile::TempDir;

    fn context() -> (TempDir, Context, Arc<Mutex<Vec<String>>>) {
        let directory = tempfile::tempdir().expect("tempdir");
        let home = directory.path().join("home");
        for path in [&home, &home.join(".config"), &home.join(".local/share")] {
            std::fs::create_dir_all(path).expect("state directory");
        }
        let events = Arc::new(Mutex::new(Vec::new()));
        let captured = Arc::clone(&events);
        let ctx = Context::with_paths(Paths {
            home,
            config_dir: directory.path().join("home/.config"),
            data_dir: directory.path().join("home/.local/share"),
        })
        .expect("context")
        .with_emitter(move |event| captured.lock().unwrap().push(event.event));
        (directory, ctx, events)
    }

    #[test]
    fn can_scan_accepts_only_a_regular_file() {
        let directory = tempfile::tempdir().expect("tempdir");
        let home = directory.path().join("home");
        for path in [&home, &home.join(".config"), &home.join(".local/share")] {
            std::fs::create_dir_all(path).expect("state directory");
        }
        let ctx = Context::with_paths(crate::common::Paths {
            home,
            config_dir: directory.path().join("home/.config"),
            data_dir: directory.path().join("home/.local/share"),
        })
        .expect("context");
        let file = directory.path().join("sample.bin");
        std::fs::write(&file, b"sample").expect("file");
        let can_scan = |path: &std::path::Path| {
            dispatch(&ctx, "can_scan", json!({"path": path_to_wire(path)})).expect("can_scan")
                ["file"]
                .clone()
        };
        assert_eq!(can_scan(&file), json!(true));
        assert_eq!(can_scan(directory.path()), json!(false));
        assert_eq!(can_scan(&directory.path().join("missing")), Value::Null);
        #[cfg(unix)]
        {
            let link = directory.path().join("link.bin");
            std::os::unix::fs::symlink(&file, &link).expect("file link");
            assert_eq!(can_scan(&link), Value::Null);
            let folder_link = directory.path().join("folder-link");
            std::os::unix::fs::symlink(directory.path(), &folder_link).expect("folder link");
            assert_eq!(can_scan(&folder_link), Value::Null);
        }
    }

    #[test]
    fn deferred_cancel_waits_for_the_scan_and_leaves_other_jobs_alone() {
        let (_directory, ctx, _events) = context();
        assert!(cancel_scan(&ctx, "vt-x").unwrap());
        let scanner_job = ctx.job("vt-x").expect("scanner job");
        assert!(!scanner_job.cancelled.load(Ordering::Acquire));
        drop(scanner_job);

        let scan = register_scan(&ctx, "vt-x").expect("scan");
        assert!(scan.job.cancelled.load(Ordering::Acquire));
    }

    #[test]
    fn cancel_during_scan_reports_true_and_suppresses_completion() {
        let (_directory, ctx, events) = context();
        let scan = register_scan(&ctx, "vt-live").expect("scan");
        assert!(cancel_scan(&ctx, "vt-live").unwrap());

        let result = finish_scan(
            &ctx,
            "vt-live",
            "/tmp/sample",
            &scan.outcome,
            VTScanResult::empty(VTScanStatus::Clean, "/tmp/sample", "abc"),
        )
        .expect("result");

        assert_eq!(result.get("status").and_then(Value::as_str), Some("error"));
        assert_eq!(
            result.get("error_message").and_then(Value::as_str),
            Some("Scan cancelled")
        );
        assert!(!events
            .lock()
            .unwrap()
            .iter()
            .any(|event| event == "virustotal-complete"));
    }

    #[test]
    fn cancel_after_finish_reports_false() {
        let (_directory, ctx, _events) = context();
        let scan = register_scan(&ctx, "vt-done").expect("scan");
        assert!(scan.outcome.finish());
        drop(scan);

        assert!(!cancel_scan(&ctx, "vt-done").unwrap());
    }

    #[test]
    fn deferred_cancels_are_bounded() {
        let (_directory, ctx, _events) = context();
        for index in 0..=SCAN_MEMORY_LIMIT {
            assert!(cancel_scan(&ctx, &format!("vt-{index}")).unwrap());
        }

        let oldest = register_scan(&ctx, "vt-0").expect("oldest");
        assert!(!oldest.job.cancelled.load(Ordering::Acquire));
        let newest = register_scan(&ctx, &format!("vt-{SCAN_MEMORY_LIMIT}")).expect("newest");
        assert!(newest.job.cancelled.load(Ordering::Acquire));
    }
}

#[cfg(test)]
mod proxy_tests {
    use super::*;
    use crate::net::proxy_route;
    use std::sync::atomic::AtomicU64;

    struct UnsupportedProxy {
        sent: AtomicU64,
    }

    impl HttpTransport for UnsupportedProxy {
        fn prepare(&self, _url: &str, _limit: Duration) -> Result<(), TransportError> {
            Err(TransportError::ProxyUnsupported)
        }

        fn execute(&self, _request: HttpRequest) -> Result<HttpResponse, TransportError> {
            self.sent.fetch_add(1, Ordering::SeqCst);
            Err(TransportError::Other)
        }
    }

    #[test]
    fn a_failed_proxy_lookup_spends_no_quota() {
        let directory = tempfile::tempdir().unwrap();
        let quota = directory.path().join(DAILY_QUOTA_FILE);
        let transport = Arc::new(UnsupportedProxy {
            sent: AtomicU64::new(0),
        });
        let client =
            VirusTotalClient::with_test_transport("key", "http://fake/api/v3", transport.clone())
                .unwrap()
                .with_rate_limits(
                    VtRateLimits {
                        per_minute: 1,
                        per_day: 10,
                    },
                    Some(quota.clone()),
                );
        let request = HttpRequest {
            method: HttpMethod::Get,
            url: "http://fake/api/v3/files/x".into(),
            timeout: Duration::from_secs(1),
            body: HttpBody::Empty,
            include_api_key: true,
        };
        for _ in 0..2 {
            let result = client.request(request.clone(), &AtomicBool::new(false));
            assert!(
                matches!(result, Err(RequestFailure::ProxyUnsupported)),
                "{result:?}"
            );
        }
        assert_eq!(transport.sent.load(Ordering::SeqCst), 0);
        assert!(!quota.exists(), "the daily count must stay untouched");
    }

    #[test]
    fn desktop_proxy_answer_is_used_in_order_of_preference() {
        let http = |uri: &str| ProxyRoute::Http(uri.to_owned());
        assert_eq!(proxy_route(["direct://"]), ProxyRoute::Direct);
        assert_eq!(
            proxy_route(["http://proxy.example:3128", "direct://"]),
            http("http://proxy.example:3128")
        );
        assert_eq!(
            proxy_route(["socks5://proxy.example:1080", "https://proxy.example"]),
            http("https://proxy.example")
        );
        assert_eq!(
            proxy_route(["direct://", "http://proxy.example"]),
            ProxyRoute::Direct
        );
        assert_eq!(
            proxy_route(["garbage", "http://proxy"]),
            http("http://proxy")
        );
        assert_eq!(proxy_route(Vec::<&str>::new()), ProxyRoute::Direct);
    }

    #[test]
    fn a_socks_only_desktop_proxy_is_never_bypassed() {
        assert_eq!(
            proxy_route(["socks5://proxy.example:1080"]),
            ProxyRoute::Unsupported
        );
        assert_eq!(proxy_route(["garbage"]), ProxyRoute::Unsupported);

        let transport = ReqwestTransport {
            api_key: HeaderValue::from_static("key"),
            origin: VT_ORIGIN.to_owned(),
            environment_proxy: false,
            routes: Mutex::new(HashMap::from([(
                "https://www.virustotal.com".to_owned(),
                ProxyRoute::Unsupported,
            )])),
            clients: Mutex::new(HashMap::new()),
        };
        let request = HttpRequest {
            method: HttpMethod::Get,
            url: "https://www.virustotal.com/api/v3/files/x".into(),
            timeout: Duration::from_secs(1),
            body: HttpBody::Empty,
            include_api_key: true,
        };
        assert_eq!(
            transport.execute(request).unwrap_err(),
            TransportError::ProxyUnsupported
        );
        assert!(transport.clients.lock().unwrap().is_empty());

        let result = request_failure_result("/tmp/a", "", RequestFailure::ProxyUnsupported);
        assert_eq!(result.error_message.as_deref(), Some(PROXY_UNSUPPORTED));
    }

    #[test]
    fn the_key_is_never_sent_to_another_origin() {
        let transport = ReqwestTransport {
            api_key: HeaderValue::from_static("key"),
            origin: VT_ORIGIN.to_owned(),
            environment_proxy: false,
            routes: Mutex::new(HashMap::new()),
            clients: Mutex::new(HashMap::new()),
        };
        assert_eq!(
            url_origin("https://www.virustotal.com/api/v3/files").as_deref(),
            Some(VT_ORIGIN)
        );
        // Plain HTTP has a different origin, so prepare refuses it before any
        // request is built. The plain-HTTP scheme is assembled at runtime so a
        // static HTTP-URL scan cannot read this rejection test as a real request.
        let plain_http = format!("{}://www.virustotal.com/_ah/upload/x", "http");
        assert_ne!(url_origin(&plain_http).as_deref(), Some(VT_ORIGIN));
        assert_eq!(
            transport
                .prepare(&plain_http, Duration::from_secs(1))
                .unwrap_err(),
            TransportError::Other
        );
        for include_api_key in [false, true] {
            for url in [
                "https://upload.example/_ah/upload/x",
                "https://www.virustotal.com:8443/_ah/upload/x",
                "https://www.virustotal.com.example/_ah/upload/x",
                "not a url",
            ] {
                let request = HttpRequest {
                    method: HttpMethod::Post,
                    url: url.into(),
                    timeout: Duration::from_secs(1),
                    body: HttpBody::Empty,
                    include_api_key,
                };
                assert_eq!(
                    transport.prepare(url, Duration::from_secs(1)).unwrap_err(),
                    TransportError::Other,
                    "prepare {url}"
                );
                assert_eq!(
                    transport.execute(request).unwrap_err(),
                    TransportError::Other,
                    "execute {url}"
                );
            }
        }
        assert!(transport.routes.lock().unwrap().is_empty());
        assert!(transport.clients.lock().unwrap().is_empty());
    }

    #[test]
    fn official_api_urls_are_exact_virustotal_https_endpoints() {
        assert!(is_official_api_url(
            "https://www.virustotal.com/api/v3/files"
        ));
        for bad in [
            "http://www.virustotal.com/api/v3/files",
            "https://api.virustotal.com/api/v3/files",
            "https://www.virustotal.com:8443/api/v3/files",
            "https://user@www.virustotal.com/api/v3/files",
            "https://www.virustotal.com/other",
            "https://www.virustotal.com/api/v3/",
        ] {
            assert!(!is_official_api_url(bad), "{bad}");
        }
    }

    #[test]
    fn large_upload_urls_are_scoped_to_the_official_upload_path() {
        assert!(is_allowed_upload_url(
            "https://www.virustotal.com/_ah/upload/opaque-token",
            VT_API_BASE,
            false
        ));
        for bad in [
            "http://www.virustotal.com/_ah/upload/opaque-token",
            "https://evil.example/_ah/upload/opaque-token",
            "https://sub.virustotal.com/_ah/upload/opaque-token",
            "https://www.virustotal.com:8443/_ah/upload/opaque-token",
            "https://user@www.virustotal.com/_ah/upload/opaque-token",
            "https://user:pass@www.virustotal.com/_ah/upload/opaque-token",
            "https://www.virustotal.com/api/v3/files/upload",
            "https://www.virustotal.com/_ah/upload/",
            "https://www.virustotal.com/_ah/upload/opaque-token?next=1",
            "https://www.virustotal.com/_ah/upload/opaque-token#fragment",
        ] {
            assert!(!is_allowed_upload_url(bad, VT_API_BASE, false), "{bad}");
        }
        assert!(is_allowed_upload_url(
            "http://fake/_ah/upload/once",
            "http://fake/api/v3",
            true
        ));
        for bad in [
            "http://evil/_ah/upload/once",
            "http://fake/upload-once",
            "http://fake/_ah/upload/",
            "http://fake/_ah/upload/once?next=1",
            "http://fake/_ah/upload/once#fragment",
            "http://user@fake/_ah/upload/once",
        ] {
            assert!(
                !is_allowed_upload_url(bad, "http://fake/api/v3", true),
                "{bad}"
            );
        }
    }
}

#[cfg(test)]
mod auto_hash_tests {
    use super::*;
    use crate::common::{Context, Paths};
    use crate::scanner::{select_auto_hash_candidates, AutoHashLimits, AutoHashProfile};
    use serde_json::json;
    use std::collections::HashMap as StdHashMap;
    use std::sync::Mutex;
    use tempfile::TempDir;

    #[derive(Default)]
    struct HashTransport {
        requests: Mutex<Vec<HttpRequest>>,
    }

    impl HttpTransport for HashTransport {
        fn execute(&self, request: HttpRequest) -> Result<HttpResponse, TransportError> {
            self.requests.lock().unwrap().push(request);
            let report = json!({
                "data": {
                    "attributes": {
                        "last_analysis_stats": {
                            "malicious": 0,
                            "suspicious": 0,
                            "undetected": 1
                        },
                        "last_analysis_results": {},
                        "last_analysis_date": 0
                    }
                }
            });
            Ok(HttpResponse {
                status: 200,
                body: report.to_string().into_bytes(),
            })
        }
    }

    fn context(events: Arc<Mutex<Vec<String>>>) -> (TempDir, Context) {
        let temp = tempfile::Builder::new()
            .prefix("linux-defender-auto-test-")
            .tempdir()
            .expect("tempdir");
        let ctx = Context::with_paths(Paths {
            home: temp.path().join("home"),
            config_dir: temp.path().join("config"),
            data_dir: temp.path().join("data"),
        })
        .expect("context")
        .with_emitter(move |event| {
            events.lock().expect("events").push(event.event);
        });
        std::fs::create_dir_all(ctx.paths.data_dir.join("logs")).expect("logs dir");
        ctx.update_settings(json!({"virustotal_auto_hash_check": true}))
            .expect("enable adaptive checks");
        (temp, ctx)
    }

    fn limits(max_files: usize, max_file_bytes: u64, max_total_bytes: u64) -> AutoHashLimits {
        AutoHashLimits {
            max_files,
            max_file_bytes,
            max_total_bytes,
        }
    }

    #[test]
    fn automatic_hash_selection_follows_profile_limits_exclusions_and_adaptive_filters() {
        let (temp, ctx) = context(Arc::new(Mutex::new(Vec::new())));
        let root = temp.path().join("root");
        std::fs::create_dir_all(root.join("sub/deep")).expect("tree");
        std::fs::write(root.join("a.txt"), b"aaaa").expect("a");
        std::fs::write(root.join("z-hard.txt"), b"dddd").expect("hardlink placeholder");
        std::fs::remove_file(root.join("z-hard.txt")).expect("placeholder");
        std::fs::hard_link(root.join("a.txt"), root.join("z-hard.txt")).expect("hardlink");
        std::fs::write(root.join("empty.txt"), b"").expect("empty");
        std::fs::write(root.join("excluded.tmp"), b"tmp").expect("excluded");
        std::fs::write(root.join(".hidden.txt"), b"hidden").expect("hidden");
        std::fs::write(root.join("sub/b.txt"), b"bb").expect("b");
        std::fs::write(root.join("sub/deep/c.txt"), b"cc").expect("c");
        let big = std::fs::File::create(root.join("big.bin")).expect("big");
        big.set_len(2 * 1024 * 1024).expect("sparse big");
        let outside = temp.path().join("outside.txt");
        std::fs::write(&outside, b"linked").expect("outside");
        std::os::unix::fs::symlink(&outside, root.join("link.txt")).expect("symlink");
        let profile = crate::dispatch(
            &ctx,
            "profiles.create",
            json!({
                "name": "Adaptive profile",
                "exclusions": {"patterns": ["*.tmp"]},
                "options": {
                    "MaxRecursion": 2,
                    "MaxFileSize": "1M",
                    "ScanHidden": false,
                    "FollowFileSymlinks": true
                }
            }),
        )
        .expect("profile");
        let selection = select_auto_hash_candidates(
            &ctx,
            &[root.to_string_lossy().into_owned()],
            true,
            AutoHashProfile {
                id: profile.get("id").and_then(Value::as_str),
                ..AutoHashProfile::default()
            },
            limits(100, VT_AUTO_HASH_MAX_BYTES, VT_AUTO_HASH_MAX_TOTAL_BYTES),
            &AtomicBool::new(false),
        )
        .expect("selection");
        let paths: Vec<_> = selection
            .candidates
            .iter()
            .map(|candidate| {
                candidate
                    .path
                    .file_name()
                    .unwrap()
                    .to_string_lossy()
                    .into_owned()
            })
            .collect();
        assert_eq!(paths, ["a.txt", "link.txt", "b.txt"]);
        assert!(selection
            .candidates
            .iter()
            .any(|candidate| candidate.path.ends_with("link.txt") && candidate.follow_symlink));
        assert_eq!(selection.skipped_reasons.get("hidden"), Some(&1));
        assert_eq!(selection.skipped_reasons.get("too_large"), Some(&1));
        assert_eq!(selection.skipped_reasons.get("empty"), Some(&1));
        assert_eq!(selection.skipped_reasons.get("excluded"), Some(&1));
        assert_eq!(selection.skipped_reasons.get("duplicate"), Some(&1));
        assert_eq!(selection.skipped_reasons.get("too_deep"), Some(&1));
        assert!(!selection.skipped_reasons.contains_key("symlink"));
        assert!(!selection.truncated);
    }

    #[test]
    fn automatic_hash_selection_is_bounded_and_deduplicates_targets() {
        let (temp, ctx) = context(Arc::new(Mutex::new(Vec::new())));
        let root = temp.path().join("many");
        std::fs::create_dir_all(root.join("nested")).expect("tree");
        for name in ["a.txt", "b.txt", "c.txt"] {
            std::fs::write(root.join(name), name.as_bytes()).expect("file");
        }
        std::fs::write(root.join("nested/deep.txt"), b"deep").expect("nested");
        let bounded = select_auto_hash_candidates(
            &ctx,
            &[root.to_string_lossy().into_owned()],
            true,
            AutoHashProfile::default(),
            limits(2, 1024, 1024 * 1024),
            &AtomicBool::new(false),
        )
        .expect("bounded selection");
        assert_eq!(bounded.candidates.len(), 2);
        assert!(bounded.truncated);
        assert_eq!(bounded.skipped_reasons.get("file_limit"), Some(&1));

        let top_level = select_auto_hash_candidates(
            &ctx,
            &[root.to_string_lossy().into_owned()],
            false,
            AutoHashProfile::default(),
            limits(10, 1024, 1024 * 1024),
            &AtomicBool::new(false),
        )
        .expect("non-recursive selection");
        assert_eq!(
            top_level
                .candidates
                .iter()
                .map(|candidate| candidate
                    .path
                    .file_name()
                    .unwrap()
                    .to_string_lossy()
                    .into_owned())
                .collect::<Vec<_>>(),
            ["a.txt", "b.txt", "c.txt"]
        );

        let raw = root.join("a.txt").to_string_lossy().into_owned();
        let duplicate = select_auto_hash_candidates(
            &ctx,
            &[raw.clone(), raw],
            true,
            AutoHashProfile::default(),
            limits(10, 1024, 1024 * 1024),
            &AtomicBool::new(false),
        )
        .expect("duplicate target selection");
        assert_eq!(duplicate.candidates.len(), 1);
        assert_eq!(duplicate.skipped_reasons.get("duplicate"), Some(&1));

        let total_bounded = select_auto_hash_candidates(
            &ctx,
            &[root.to_string_lossy().into_owned()],
            false,
            AutoHashProfile::default(),
            limits(10, 1024, 6),
            &AtomicBool::new(false),
        )
        .expect("total size selection");
        assert_eq!(total_bounded.candidates.len(), 1);
        assert!(total_bounded.truncated);
        assert_eq!(
            total_bounded.skipped_reasons.get("total_size_limit"),
            Some(&1)
        );
    }

    #[test]
    fn automatic_hash_selection_honors_profile_max_files_and_loads_custom_profile_by_name() {
        let (temp, ctx) = context(Arc::new(Mutex::new(Vec::new())));
        let root = temp.path().join("root");
        std::fs::create_dir_all(&root).expect("root");
        std::fs::write(root.join("a.txt"), b"a").expect("a");
        std::fs::write(root.join("b.txt"), b"b").expect("b");
        crate::dispatch(
            &ctx,
            "profiles.create",
            json!({"name": "Only one", "options": {"MaxFiles": 1}}),
        )
        .expect("profile");
        let selection = select_auto_hash_candidates(
            &ctx,
            &[root.to_string_lossy().into_owned()],
            true,
            AutoHashProfile {
                name: Some("Only one"),
                ..AutoHashProfile::default()
            },
            limits(100, 1024, 1024 * 1024),
            &AtomicBool::new(false),
        )
        .expect("profile by name");
        assert_eq!(selection.candidates.len(), 1);
        assert!(selection.truncated);
        assert_eq!(selection.skipped_reasons.get("file_limit"), Some(&1));
    }

    #[test]
    fn automatic_hash_selection_skips_symlinks_and_includes_hidden_by_default() {
        let (temp, ctx) = context(Arc::new(Mutex::new(Vec::new())));
        let root = temp.path().join("root");
        std::fs::create_dir_all(&root).expect("root");
        std::fs::write(root.join(".hidden.txt"), b"hidden").expect("hidden");
        std::fs::write(root.join("a.txt"), b"a").expect("a");
        std::os::unix::fs::symlink(root.join("a.txt"), root.join("link.txt")).expect("link");
        let selection = select_auto_hash_candidates(
            &ctx,
            &[root.to_string_lossy().into_owned()],
            true,
            AutoHashProfile::default(),
            limits(10, 1024, 1024 * 1024),
            &AtomicBool::new(false),
        )
        .expect("selection");
        assert_eq!(
            selection
                .candidates
                .iter()
                .map(|candidate| candidate
                    .path
                    .file_name()
                    .unwrap()
                    .to_string_lossy()
                    .into_owned())
                .collect::<Vec<_>>(),
            [".hidden.txt", "a.txt"]
        );
        assert_eq!(selection.skipped_reasons.get("symlink"), Some(&1));
    }

    #[test]
    fn automatic_hash_check_runs_through_scan_profiles_without_uploading() {
        let events = Arc::new(Mutex::new(Vec::new()));
        let (temp, ctx) = context(Arc::clone(&events));
        let root = temp.path().join("root");
        std::fs::create_dir_all(root.join("sub/deep")).expect("tree");
        std::fs::write(root.join("a.txt"), b"alpha").expect("a");
        std::fs::write(root.join("sub/b.txt"), b"beta").expect("b");
        std::fs::write(root.join("sub/deep/c.txt"), b"gamma").expect("c");
        std::fs::write(root.join("excluded.tmp"), b"excluded").expect("excluded");
        let outside = temp.path().join("outside.txt");
        std::fs::write(&outside, b"linked").expect("outside");
        std::os::unix::fs::symlink(&outside, root.join("link.txt")).expect("symlink");
        let profile = crate::dispatch(
            &ctx,
            "profiles.create",
            json!({
                "name": "Auto runner profile",
                "exclusions": {"patterns": ["*.tmp"]},
                "options": {"MaxRecursion": 2, "FollowFileSymlinks": true}
            }),
        )
        .expect("profile");
        let transport = Arc::new(HashTransport::default());
        let client =
            VirusTotalClient::with_test_transport("key", "http://fake/api/v3", transport.clone())
                .expect("client")
                .with_rate_limits(
                    VtRateLimits {
                        per_minute: 0,
                        per_day: 0,
                    },
                    None,
                );
        let response = auto_hash_check_inner(
            &ctx,
            &json!({
                "scan_id": "scan-auto-1",
                "paths": [root.to_string_lossy()],
                "profile_id": profile.get("id").cloned().unwrap()
            }),
            &AtomicBool::new(false),
            Some("scan-auto-1"),
            Some(client),
        )
        .expect("auto hash");
        assert_eq!(response["enabled"], true);
        assert_eq!(response["skipped"], false);
        assert_eq!(response["checked"], 3);
        assert_eq!(response["eligible_files"], 3);
        assert_eq!(response["results"].as_array().unwrap().len(), 3);
        assert!(response["results"]
            .as_array()
            .unwrap()
            .iter()
            .all(|result| result["status"] == "clean"));
        assert_eq!(response["skipped_reasons"]["excluded"], 1);
        assert_eq!(response["skipped_reasons"]["too_deep"], 1);
        assert_eq!(response["scan_id"], "scan-auto-1");
        let requests = transport.requests.lock().unwrap().clone();
        assert_eq!(requests.len(), 3);
        for request in requests {
            assert!(matches!(request.method, HttpMethod::Get));
            assert!(request.url.contains("/files/"));
            assert!(matches!(request.body, HttpBody::Empty));
            assert!(!request.url.contains("upload"));
        }
        let events = events.lock().unwrap().clone();
        assert!(events.iter().any(|event| event == "virustotal-auto-start"));
    }

    #[test]
    fn automatic_hash_check_reuses_identical_content_and_emits_incremental_progress() {
        let events = Arc::new(Mutex::new(Vec::new()));
        let (temp, ctx) = context(Arc::clone(&events));
        let root = temp.path().join("root");
        std::fs::create_dir_all(&root).expect("root");
        std::fs::write(root.join("a.txt"), b"same content").expect("a");
        std::fs::write(root.join("b.txt"), b"same content").expect("b");
        std::fs::write(root.join("c.txt"), b"different content").expect("c");
        let transport = Arc::new(HashTransport::default());
        let client =
            VirusTotalClient::with_test_transport("key", "http://fake/api/v3", transport.clone())
                .expect("client")
                .with_rate_limits(
                    VtRateLimits {
                        per_minute: 0,
                        per_day: 0,
                    },
                    None,
                );
        let response = auto_hash_check_inner(
            &ctx,
            &json!({
                "scan_id": "scan-dedupe",
                "paths": [root.to_string_lossy()],
            }),
            &AtomicBool::new(false),
            Some("scan-dedupe"),
            Some(client),
        )
        .expect("auto hash");
        assert_eq!(response["checked"], 3);
        assert_eq!(response["eligible_files"], 3);
        let results = response["results"].as_array().expect("results");
        assert_eq!(results.len(), 3);
        let mut paths = results
            .iter()
            .map(|result| result["file_path"].as_str().expect("path").to_owned())
            .collect::<Vec<_>>();
        paths.sort();
        assert_eq!(
            paths,
            [
                root.join("a.txt").to_string_lossy().into_owned(),
                root.join("b.txt").to_string_lossy().into_owned(),
                root.join("c.txt").to_string_lossy().into_owned(),
            ]
        );
        assert_eq!(results[0]["sha256"], results[1]["sha256"]);
        assert_ne!(results[0]["sha256"], results[2]["sha256"]);
        assert!(results.iter().all(|result| result["status"] == "clean"));
        let requests = transport.requests.lock().unwrap().clone();
        assert_eq!(
            requests.len(),
            2,
            "identical content must share one hash lookup"
        );
        assert!(requests
            .iter()
            .all(|request| matches!(request.method, HttpMethod::Get)
                && matches!(request.body, HttpBody::Empty)));
        let logs = crate::logs::dispatch(&ctx, "list", json!({"log_type": "virustotal"}))
            .expect("logs")
            .as_array()
            .expect("log array")
            .len();
        assert_eq!(
            logs, 3,
            "every checked file still receives its own log entry"
        );
        let events = events.lock().unwrap().clone();
        assert_eq!(
            events
                .iter()
                .filter(|event| *event == "virustotal-auto-progress")
                .count(),
            3
        );
        assert_eq!(
            events
                .iter()
                .filter(|event| *event == "virustotal-auto-start")
                .count(),
            1
        );
    }

    #[test]
    fn waiting_for_an_automatic_pass_wakes_when_it_is_recorded() {
        let (_temp, ctx) = context(Arc::new(Mutex::new(Vec::new())));
        let registry = auto_hash_registry(&ctx).expect("registry");
        registry
            .inner
            .lock()
            .expect("registry lock")
            .active
            .insert("scan-wait".into(), Instant::now());
        let worker_ctx = ctx.clone();
        let worker = thread::spawn(move || {
            thread::sleep(Duration::from_millis(20));
            let registry = auto_hash_registry(&worker_ctx).expect("worker registry");
            record_auto_hash_result(
                &registry,
                "scan-wait",
                json!({"enabled": true, "reason": "no_key"}),
            );
        });
        let waited = wait_for_auto_hash(&ctx, "scan-wait").expect("waited response");
        worker.join().expect("worker thread");
        assert_eq!(waited["reason"], "no_key");
        let inner = registry.inner.lock().expect("registry lock");
        assert!(!inner.active.contains_key("scan-wait"));
        assert_eq!(
            inner.cached("scan-wait").expect("cached")["reason"],
            "no_key"
        );
        assert!(!auto_hash_reported_detections(&waited));
        assert!(auto_hash_reported_detections(&json!({
            "results": [{"status": "detected", "detections": 2}]
        })));
        assert!(auto_hash_reported_detections(&json!({
            "results": [{"status": "clean", "detections": 3}]
        })));
        drop(inner);
        assert!(wait_for_auto_hash(&ctx, "missing-scan").is_none());
    }

    #[test]
    fn automatic_hash_check_refuses_when_the_setting_is_off() {
        let temp = tempfile::tempdir().expect("tempdir");
        let ctx = Context::with_paths(Paths {
            home: temp.path().join("home"),
            config_dir: temp.path().join("config"),
            data_dir: temp.path().join("data"),
        })
        .expect("context");
        let response =
            dispatch(&ctx, "auto_hash_check", json!({"paths": []})).expect("disabled response");
        assert_eq!(response["enabled"], false);
        assert_eq!(response["skipped"], true);
        assert_eq!(response["reason"], "disabled");
        assert_eq!(response["results"], json!([]));
        let _: StdHashMap<String, String> = StdHashMap::new();
    }
}

#[cfg(test)]
mod url_log_tests {
    use super::*;
    use crate::common::{Context, Paths};
    use tempfile::TempDir;

    fn context() -> (TempDir, Context) {
        let temp = tempfile::tempdir().expect("tempdir");
        let ctx = Context::with_paths(Paths {
            home: temp.path().join("home"),
            config_dir: temp.path().join("config"),
            data_dir: temp.path().join("data"),
        })
        .expect("context");
        (temp, ctx)
    }

    #[test]
    fn url_logs_keep_hash_duration_and_never_the_raw_url() {
        let (_temp, ctx) = context();
        let raw_url = "https://example.org/private?token=secret";
        let clean = VTUrlScanResult {
            status: VTScanStatus::Clean,
            url: raw_url.to_owned(),
            sha256: sha256_hex(raw_url),
            analysis_id: Some("u-analysis-1".to_owned()),
            detections: 0,
            total_engines: 90,
            detection_details: Vec::new(),
            analysis_url: Some("https://www.virustotal.com/gui/analysis/u-analysis-1".to_owned()),
            error_message: None,
            duration: 1.4,
        };
        save_url_log(&ctx, &clean);
        let failed = VTUrlScanResult::error("HTTPS://Example.ORG:443/private", "Scan cancelled");
        save_url_log(&ctx, &failed);

        let entries = crate::logs::dispatch(&ctx, "list", json!({"log_type": "virustotal"}))
            .expect("list logs");
        let entries = entries.as_array().expect("log array");
        assert_eq!(entries.len(), 2);
        for entry in entries {
            assert_eq!(entry["type"], "virustotal");
            assert_eq!(entry["path"], Value::Null);
            assert_eq!(entry["scheduled"], false);
            assert_eq!(entry["sha256"].as_str().map(str::len), Some(64));
            assert!(entry["duration"].as_f64().unwrap_or_default() >= 0.0);
            let serialized = entry.to_string();
            assert!(!serialized.contains("example.org"), "{serialized}");
            assert!(!serialized.contains("token=secret"), "{serialized}");
        }
        let clean_found = entries
            .iter()
            .find(|entry| entry["status"] == "clean")
            .expect("clean entry");
        assert_eq!(clean_found["sha256"], sha256_hex(raw_url));
        assert_eq!(clean_found["duration"], 1.4);
        let failed_found = entries
            .iter()
            .find(|entry| entry["status"] == "error")
            .expect("error entry");
        assert_eq!(
            failed_found["sha256"],
            sha256_hex("https://example.org/private")
        );
    }
}
