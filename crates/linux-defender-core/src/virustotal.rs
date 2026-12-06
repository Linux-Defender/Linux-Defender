use crate::credentials::{Account, CredentialStore};
use crate::{
    common::{path_from_wire, path_to_wire},
    AppResult, Context,
};
use reqwest::blocking::{multipart, Client};
use reqwest::header::HeaderValue;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::HashMap;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Seek, SeekFrom};
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicU8, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use url::Url;
use walkdir::WalkDir;

pub const VT_API_BASE: &str = "https://www.virustotal.com/api/v3";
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
        Self {
            status: VTScanStatus::Error,
            url: url.to_owned(),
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
        Self {
            status,
            file_path: file_path.into(),
            sha256: sha256.into(),
            detections: 0,
            total_engines: 0,
            detection_details: Vec::new(),
            scan_date: None,
            permalink: None,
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
}

impl PinnedFile {
    fn open(path: &Path) -> Result<Self, &'static str> {
        let file = OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC | libc::O_NONBLOCK)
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
        })
    }

    fn path_unchanged(&self) -> bool {
        OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC | libc::O_NONBLOCK)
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
        let mut buffer = [0u8; 8192];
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
    Other,
}

/// Kept deliberately narrow so tests can assert real HTTP protocol decisions
/// without touching a keyring or network account.
pub trait HttpTransport: Send + Sync {
    fn execute(&self, request: HttpRequest) -> Result<HttpResponse, TransportError>;
}

struct ReqwestTransport {
    client: Client,
    api_key: HeaderValue,
}

impl ReqwestTransport {
    fn new(api_key: &str) -> AppResult<Self> {
        // Secret Service and pasted input may carry surrounding whitespace;
        // HeaderValue rejects control characters such as a trailing newline.
        let api_key = HeaderValue::from_str(api_key.trim()).map_err(|_| "Invalid API key")?;
        let client = Client::builder()
            // Never inherit HTTP(S)_PROXY, ALL_PROXY, or REQUESTS_CA_BUNDLE.
            .no_proxy()
            .use_rustls_tls()
            .redirect(reqwest::redirect::Policy::none())
            .build()
            .map_err(|_| "Unable to initialize VirusTotal connection")?;
        Ok(Self { client, api_key })
    }
}
fn classify_transport_error(error: reqwest::Error) -> TransportError {
    if error.is_timeout() {
        TransportError::Timeout
    } else if error.is_connect() {
        TransportError::Connection
    } else {
        TransportError::Other
    }
}

impl HttpTransport for ReqwestTransport {
    fn execute(&self, request: HttpRequest) -> Result<HttpResponse, TransportError> {
        let builder = match request.method {
            HttpMethod::Get => self.client.get(&request.url),
            HttpMethod::Post => self.client.post(&request.url),
        }
        .timeout(request.timeout);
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
            let official = reqwest::Url::parse(&request.url).is_ok_and(|url| {
                let host = url.host_str().unwrap_or_default();
                url.scheme() == "https"
                    && (host == "www.virustotal.com" || host.ends_with(".virustotal.com"))
            });
            if !official {
                return Err(TransportError::Other);
            }
            builder.header("x-apikey", self.api_key.clone()).send()
        } else {
            builder.send()
        }
        .map_err(classify_transport_error)?;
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
}

impl VirusTotalClient {
    pub fn new(api_key: &str) -> AppResult<Self> {
        Self::with_limiter(
            api_key,
            VT_API_BASE,
            Arc::new(ReqwestTransport::new(api_key)?),
            Arc::new(RateLimiter::new()),
        )
    }

    fn new_for_context(ctx: &Context, api_key: &str) -> AppResult<Self> {
        let state = ctx.shared_state(VtRateState::new)?;
        Self::with_limiter(
            api_key,
            VT_API_BASE,
            Arc::new(ReqwestTransport::new(api_key)?),
            Arc::clone(&state.limiter),
        )
    }

    pub fn with_transport(
        api_key: &str,
        base_url: impl Into<String>,
        transport: Arc<dyn HttpTransport>,
    ) -> AppResult<Self> {
        Self::with_limiter(api_key, base_url, transport, Arc::new(RateLimiter::new()))
    }

    fn with_limiter(
        api_key: &str,
        base_url: impl Into<String>,
        transport: Arc<dyn HttpTransport>,
        limiter: Arc<RateLimiter>,
    ) -> AppResult<Self> {
        if api_key.is_empty() {
            return Err("API key not configured".into());
        }
        Ok(Self {
            base_url: base_url.into().trim_end_matches('/').to_owned(),
            transport,
            limiter,
        })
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
            Ok(url) => self.scan_url_inner(&url, cancelled),
            Err(message) => VTUrlScanResult::error("", message),
        };
        result.duration = started.elapsed().as_secs_f64();
        result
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
                        RequestFailure::Authentication | RequestFailure::Permission => {
                            "Invalid API key"
                        }
                        RequestFailure::Timeout => "Request timed out after retries",
                        RequestFailure::Connection => "Network connection failed after retries",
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
            Err(RequestFailure::Authentication) => {
                VTScanResult::error("", sha256, "Invalid API key")
            }
            Err(RequestFailure::Permission) => {
                VTScanResult::error("", sha256, "API key lacks required permissions")
            }
            Err(RequestFailure::Timeout) => {
                VTScanResult::error("", sha256, "Request timed out after retries")
            }
            Err(RequestFailure::Connection) => {
                VTScanResult::error("", sha256, "Network connection failed after retries")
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
                    let Ok(parsed) = Url::parse(&raw_url) else {
                        return VTScanResult::error(
                            file_path,
                            sha256,
                            "Failed to obtain upload URL for large file",
                        );
                    };
                    let host = parsed.host_str().unwrap_or_default();
                    let official_host =
                        host == "www.virustotal.com" || host.ends_with(".virustotal.com");
                    // A non-official base_url is the test transport override;
                    // it never receives the API key (include_api_key: false).
                    let allowed = parsed.username().is_empty()
                        && parsed.password().is_none()
                        && !host.is_empty()
                        && (parsed.scheme() == "https" && official_host
                            || self.base_url.starts_with("http://"));
                    if !allowed {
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
        let total_engines = stats.values().filter_map(Value::as_u64).sum();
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
        self.wait_for_rate_limit(cancelled)?;
        for attempt in 0..VT_MAX_RETRIES {
            if cancelled.load(Ordering::Relaxed) {
                return Err(RequestFailure::Cancelled);
            }
            let file_upload = matches!(request.body, HttpBody::File { .. });
            match self.transport.execute(request.clone()) {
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
            let wait = {
                let mut history = self
                    .limiter
                    .history
                    .lock()
                    .map_err(|_| RequestFailure::Other)?;
                let now = Instant::now();
                history
                    .minute_requests
                    .retain(|timestamp| now.duration_since(*timestamp) < VT_RATE_LIMIT_WINDOW);
                history.daily_requests.retain(|timestamp| {
                    now.duration_since(*timestamp) < VT_DAILY_RATE_LIMIT_WINDOW
                });
                if history.daily_requests.len() >= VT_DAILY_RATE_LIMIT_REQUESTS {
                    return Err(RequestFailure::RateLimited);
                }
                if history.minute_requests.len() < VT_RATE_LIMIT_REQUESTS {
                    history.minute_requests.push(now);
                    history.daily_requests.push(now);
                    return Ok(());
                }
                VT_RATE_LIMIT_WINDOW.saturating_sub(now.duration_since(history.minute_requests[0]))
            };
            if !interruptible_sleep(wait.min(Duration::from_secs(5)), cancelled) {
                return Err(RequestFailure::Cancelled);
            }
        }
    }
}

#[derive(Debug, Clone, Copy)]
enum RequestFailure {
    Cancelled,
    RateLimited,
    Authentication,
    Permission,
    Timeout,
    Connection,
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
        "Invalid API key" => tr(ctx, "Invalid API key"),
        "Request timed out after retries" => tr(ctx, "Request timed out after retries"),
        "Network connection failed after retries" => {
            tr(ctx, "Network connection failed after retries")
        }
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
            "path": Value::Null,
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
        RequestFailure::Cancelled => VTScanResult::error(file_path, sha256, "Scan cancelled"),
        RequestFailure::Authentication => VTScanResult::error(file_path, sha256, "Invalid API key"),
        RequestFailure::Permission => {
            VTScanResult::error(file_path, sha256, "API key lacks required permissions")
        }
        RequestFailure::Timeout => {
            VTScanResult::error(file_path, sha256, "Request timed out after retries")
        }
        RequestFailure::Connection => {
            VTScanResult::error(file_path, sha256, "Network connection failed after retries")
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
        RequestFailure::Authentication => VTUrlScanResult::error(url, "Invalid API key"),
        RequestFailure::Permission => {
            VTUrlScanResult::error(url, "API key lacks required permissions")
        }
        RequestFailure::Timeout => VTUrlScanResult::error(url, "Request timed out after retries"),
        RequestFailure::Connection => {
            VTUrlScanResult::error(url, "Network connection failed after retries")
        }
        RequestFailure::Other => VTUrlScanResult::error(url, "Request failed"),
    };
    if matches!(failure, RequestFailure::RateLimited) {
        result.status = VTScanStatus::RateLimited;
    }
    result
}

fn url_analysis_pending(url: &str, analysis_id: &str, analysis_url: &str) -> VTUrlScanResult {
    VTUrlScanResult {
        status: VTScanStatus::Pending,
        url: url.to_owned(),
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
    let total_engines = stats.values().filter_map(Value::as_u64).sum();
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
const VT_AUTO_HASH_MAX_FILES: usize = 20;
/// Maximum file size hashed by the automatic lookup (avoids expensive hashes).
const VT_AUTO_HASH_MAX_BYTES: u64 = 100 * 1024 * 1024;

/// Opt-in post-scan hash lookup. It never uploads a file: it computes SHA-256
/// locally and asks VirusTotal only for an existing report. Both the opt-in
/// setting and a configured key are required; everything else is skipped.
fn auto_hash_check(ctx: &Context, args: &Value) -> AppResult<Value> {
    let enabled = ctx
        .settings()?
        .get("virustotal_auto_hash_check")
        .and_then(Value::as_bool)
        .unwrap_or(false);
    if !enabled {
        return Ok(json!({"enabled": false, "skipped": true, "reason": "disabled", "results": []}));
    }
    let key = match CredentialStore::new(ctx).get(Account::VirusTotalApiKey)? {
        Some(key) => key,
        None => {
            return Ok(json!({"enabled": true, "skipped": true, "reason": "no_key", "results": []}))
        }
    };
    let paths: Vec<String> =
        serde_json::from_value(args.get("paths").cloned().unwrap_or_else(|| json!([])))
            .map_err(|_| "Automatic hash check paths are invalid")?;
    if paths.is_empty() {
        return Ok(json!({"enabled": true, "skipped": true, "reason": "no_paths", "results": []}));
    }
    let client = VirusTotalClient::new_for_context(ctx, &key)?;
    let cancelled = std::sync::atomic::AtomicBool::new(false);
    let mut results = Vec::new();
    let mut seen = std::collections::HashSet::new();
    let mut checked = 0usize;
    let mut skipped_files = 0usize;
    for raw in paths {
        if checked >= VT_AUTO_HASH_MAX_FILES {
            break;
        }
        let path = std::path::Path::new(&raw);
        let pinned = match PinnedFile::open(path) {
            Ok(pinned) => pinned,
            Err(_) => {
                skipped_files += 1;
                continue;
            }
        };
        if pinned.identity.size > VT_AUTO_HASH_MAX_BYTES || !seen.insert(raw.clone()) {
            skipped_files += 1;
            continue;
        }
        let sha256 = match pinned.calculate_sha256(&cancelled, None) {
            Ok(hash) if pinned.unchanged() => hash,
            _ => {
                skipped_files += 1;
                continue;
            }
        };
        checked += 1;
        let mut result = client.check_file_hash(&sha256, &cancelled);
        result.file_path = raw;
        localize_result(ctx, &mut result);
        save_log(ctx, &result);
        if let Ok(value) = serde_json::to_value(&result) {
            results.push(value);
        }
    }
    let response = json!({
        "enabled": true,
        "skipped": false,
        "checked": checked,
        "skipped_files": skipped_files,
        "results": results,
    });
    ctx.emit("virustotal-auto-complete", response.clone());
    Ok(response)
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
                result = VTUrlScanResult::error(url, "Scan cancelled");
            }
            if let Some(message) = result.error_message.take() {
                result.error_message = Some(localize_known(ctx, &message));
            }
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
        _ => Err(format!("Unknown virustotal action: {action}")),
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
