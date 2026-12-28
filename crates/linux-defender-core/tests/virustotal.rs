use linux_defender_core::credentials::{
    attributes, mask_api_key, validate_virustotal_api_key, Account, SERVICE_NAME,
};
use linux_defender_core::virustotal::{
    preview_folder, HttpBody, HttpRequest, HttpResponse, HttpTransport, TransportError,
    VTScanStatus, VirusTotalClient, VT_FOLDER_MAX_FILES,
};
use std::collections::VecDeque;
use std::ffi::CString;
use std::fs::{self, File};
use std::io::Write;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::symlink;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use tempfile::TempDir;

#[derive(Default)]
struct FakeHttp {
    requests: Mutex<Vec<HttpRequest>>,
    responses: Mutex<VecDeque<Result<HttpResponse, TransportError>>>,
}

impl FakeHttp {
    fn scripted(responses: Vec<Result<HttpResponse, TransportError>>) -> Self {
        Self {
            requests: Mutex::new(Vec::new()),
            responses: Mutex::new(responses.into()),
        }
    }

    fn requests(&self) -> Vec<HttpRequest> {
        self.requests.lock().unwrap().clone()
    }
}

impl HttpTransport for FakeHttp {
    fn execute(&self, request: HttpRequest) -> Result<HttpResponse, TransportError> {
        self.requests.lock().unwrap().push(request);
        self.responses
            .lock()
            .unwrap()
            .pop_front()
            .expect("fake protocol response was not scripted")
    }
}
struct SwapAfterLookupHttp {
    selected: PathBuf,
    replacement: PathBuf,
    requests: Mutex<Vec<HttpRequest>>,
    responses: Mutex<VecDeque<Result<HttpResponse, TransportError>>>,
    swapped: AtomicBool,
}

impl SwapAfterLookupHttp {
    fn scripted(
        selected: PathBuf,
        replacement: PathBuf,
        responses: Vec<Result<HttpResponse, TransportError>>,
    ) -> Self {
        Self {
            selected,
            replacement,
            requests: Mutex::new(Vec::new()),
            responses: Mutex::new(responses.into()),
            swapped: AtomicBool::new(false),
        }
    }

    fn requests(&self) -> Vec<HttpRequest> {
        self.requests.lock().unwrap().clone()
    }
}

impl HttpTransport for SwapAfterLookupHttp {
    fn execute(&self, request: HttpRequest) -> Result<HttpResponse, TransportError> {
        if matches!(&request.body, HttpBody::Empty)
            && request.url.contains("/files/")
            && !self.swapped.swap(true, Ordering::SeqCst)
        {
            fs::remove_file(&self.selected).unwrap();
            symlink(&self.replacement, &self.selected).unwrap();
        }
        self.requests.lock().unwrap().push(request);
        self.responses
            .lock()
            .unwrap()
            .pop_front()
            .expect("fake protocol response was not scripted")
    }
}

fn json_response(status: u16, value: &str) -> Result<HttpResponse, TransportError> {
    Ok(HttpResponse {
        status,
        body: value.as_bytes().to_vec(),
    })
}

fn fixture_dir() -> TempDir {
    tempfile::tempdir().unwrap()
}

fn temporary_file(directory: &TempDir, name: &str, contents: &[u8]) -> PathBuf {
    let path = directory.path().join(name);
    let mut file = File::create(&path).unwrap();
    file.write_all(contents).unwrap();
    path
}

fn report(malicious: u64, suspicious: u64) -> String {
    serde_json::json!({
        "data": {
            "attributes": {
                "last_analysis_stats": {
                    "malicious": malicious,
                    "suspicious": suspicious,
                    "undetected": 50,
                    "timeout": 2,
                    "custom_bucket": 3,
                },
                "last_analysis_results": {
                    "Engine A": {"category": "malicious", "result": "Example"},
                    "Engine B": {"category": "suspicious", "result": null},
                    "Engine C": {"category": "undetected", "result": null},
                },
                "last_analysis_date": 0,
            }
        }
    })
    .to_string()
}

#[test]
fn credential_attributes_and_key_format_match_python_keyring_records() {
    let vt_attributes = attributes(Account::VirusTotalApiKey);
    assert_eq!(vt_attributes.get("service"), Some(&SERVICE_NAME));
    assert_eq!(vt_attributes.get("username"), Some(&"virustotal_api_key"));
    assert_eq!(
        attributes(Account::PortmasterApiToken).get("username"),
        Some(&"portmaster_api_token")
    );

    assert!(validate_virustotal_api_key(&"A1".repeat(32)).is_ok());
    // Pasting a key with a trailing newline must not corrupt the header.
    assert!(validate_virustotal_api_key(&format!("{}\n", "A1".repeat(32))).is_ok());
    assert!(validate_virustotal_api_key(&"a".repeat(63)).is_err());
    assert!(validate_virustotal_api_key(&format!("{}g", "a".repeat(63))).is_err());
    // Never disclose key characters in IPC replies, even short ones.
    assert_eq!(mask_api_key(Some("abcdef0123456789")), "••••••••");
    assert_eq!(mask_api_key(Some("short")), "••••••••");
    assert_eq!(mask_api_key(Some("")), "Not set");
    assert_eq!(mask_api_key(None), "Not set");
}

#[test]
fn fake_http_hash_lookup_counts_only_engines_that_scanned_without_uploading() {
    let fake = Arc::new(FakeHttp::scripted(vec![json_response(200, &report(1, 1))]));
    let client =
        VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake.clone()).unwrap();
    let fixture = fixture_dir();
    let path = temporary_file(&fixture, "known", b"known");
    let result = client.scan_file(path.to_str().unwrap(), &AtomicBool::new(false));

    assert_eq!(result.status, VTScanStatus::Detected);
    assert_eq!(result.detections, 2);
    // timeout and unknown buckets are not engines that scanned the file
    assert_eq!(result.total_engines, 52);
    assert_eq!(result.detection_details.len(), 2);
    assert_eq!(
        result.scan_date.as_deref(),
        Some("1970-01-01T00:00:00+00:00")
    );
    let requests = fake.requests();
    assert_eq!(requests.len(), 1);
    assert!(requests[0].url.contains("/files/"));
    assert!(matches!(requests[0].body, HttpBody::Empty));
}

#[test]
fn scan_accepts_percent_encoded_local_file_uri_without_changing_result_identity() {
    let fake = Arc::new(FakeHttp::scripted(vec![json_response(200, &report(0, 0))]));
    let client =
        VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake.clone()).unwrap();
    let fixture = fixture_dir();
    let path = temporary_file(&fixture, "scan target", b"known URI sample");
    let uri = format!("file://{}", path.to_str().unwrap().replace(' ', "%20"));

    let result = client.scan_file(&uri, &AtomicBool::new(false));

    assert_eq!(result.status, VTScanStatus::Clean);
    assert_eq!(result.file_path, uri);
    assert_eq!(fake.requests().len(), 1);
}

#[test]
fn folder_preview_is_sorted_skips_symlinks_and_reports_sizes() {
    let fixture = fixture_dir();
    let folder = fixture.path().join("folder");
    fs::create_dir_all(folder.join("nested")).unwrap();
    fs::write(folder.join("z.txt"), b"123").unwrap();
    fs::write(folder.join("nested/a.txt"), b"12").unwrap();
    symlink(folder.join("z.txt"), folder.join("link.txt")).unwrap();

    let preview = preview_folder(folder.to_str().unwrap()).unwrap();

    assert_eq!(preview.files.len(), 2);
    assert!(preview.files[0].path.ends_with("nested/a.txt"));
    assert!(preview.files[1].path.ends_with("z.txt"));
    assert_eq!(preview.files.iter().map(|file| file.size).sum::<u64>(), 5);
    assert_eq!(preview.total_bytes, 5);
    assert_eq!(preview.skipped_entries, 1);
}

#[test]
fn folder_preview_rejects_a_symlink_root_and_enforces_file_count_limit() {
    let fixture = fixture_dir();
    let folder = fixture.path().join("many");
    fs::create_dir_all(&folder).unwrap();
    for index in 0..=VT_FOLDER_MAX_FILES {
        fs::write(folder.join(format!("{index}.txt")), b"x").unwrap();
    }
    let alias = fixture.path().join("alias");
    symlink(&folder, &alias).unwrap();

    assert!(preview_folder(alias.to_str().unwrap()).is_err());
    assert!(preview_folder(folder.to_str().unwrap())
        .unwrap_err()
        .to_string()
        .contains("file VirusTotal limit"));
}

#[test]
fn progress_callback_reports_hash_lookup_and_analysis_link() {
    let fake = Arc::new(FakeHttp::scripted(vec![
        json_response(404, "{}"),
        json_response(200, r#"{"data":{"id":"analysis-123"}}"#),
        json_response(200, r#"{"data":{"attributes":{"status":"completed"}}}"#),
        json_response(200, &report(0, 0)),
    ]));
    let client = VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake).unwrap();
    let fixture = fixture_dir();
    let path = temporary_file(&fixture, "progress", b"content needing upload");
    let events = Arc::new(Mutex::new(Vec::new()));
    let captured = Arc::clone(&events);
    let expected = VirusTotalClient::calculate_sha256(&path, &AtomicBool::new(false)).unwrap();
    let result = client.scan_file_with_upload_and_progress(
        path.to_str().unwrap(),
        &expected,
        &AtomicBool::new(false),
        Arc::new(move |event| captured.lock().unwrap().push(event)),
    );

    assert_eq!(result.status, VTScanStatus::Clean);
    let events = events.lock().unwrap();
    assert!(events.iter().any(|event| event.stage == "hashing"));
    assert!(events.iter().any(|event| event.stage == "checking"));
    assert!(events.iter().any(|event| event.stage == "uploading"));
    assert!(events.iter().any(|event| {
        event.stage == "analyzing"
            && event.analysis_url.as_deref()
                == Some("https://www.virustotal.com/gui/analysis/analysis-123")
    }));
}

#[test]
fn fake_http_unknown_file_uses_direct_streaming_upload_then_poll_and_hash_lookup() {
    let fake = Arc::new(FakeHttp::scripted(vec![
        json_response(404, "{}"),
        json_response(200, r#"{"data":{"id":"analysis-123"}}"#),
        json_response(200, r#"{"data":{"attributes":{"status":"completed"}}}"#),
        json_response(200, &report(0, 0)),
    ]));
    let client =
        VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake.clone()).unwrap();
    let fixture = fixture_dir();
    let path = temporary_file(&fixture, "unknown", b"previously unknown content");
    let expected = VirusTotalClient::calculate_sha256(&path, &AtomicBool::new(false)).unwrap();
    let result =
        client.scan_file_with_upload(path.to_str().unwrap(), &expected, &AtomicBool::new(false));

    assert_eq!(result.status, VTScanStatus::Clean);
    let requests = fake.requests();
    assert_eq!(requests.len(), 4);
    assert!(requests[0].url.contains("/files/"));
    assert!(requests[1].url.ends_with("/files"));
    assert!(matches!(requests[1].body, HttpBody::File { .. }));
    assert!(requests[2].url.ends_with("/analyses/analysis-123"));
    assert!(requests[3].url.contains("/files/"));
}

#[test]
fn path_substitution_is_rejected_before_upload() {
    let fixture = fixture_dir();
    let selected = temporary_file(&fixture, "selected", b"selected sample");
    let replacement = temporary_file(&fixture, "replacement", b"replacement bytes");
    let fake = Arc::new(SwapAfterLookupHttp::scripted(
        selected.clone(),
        replacement,
        vec![json_response(404, "{}")],
    ));
    let client =
        VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake.clone()).unwrap();

    let expected = VirusTotalClient::calculate_sha256(&selected, &AtomicBool::new(false)).unwrap();
    let result = client.scan_file_with_upload(
        selected.to_str().unwrap(),
        &expected,
        &AtomicBool::new(false),
    );

    assert_eq!(result.status, VTScanStatus::Error);
    assert_eq!(
        result.error_message.as_deref(),
        Some("File changed before upload")
    );
    let requests = fake.requests();
    assert_eq!(requests.len(), 1);
    assert!(matches!(requests[0].body, HttpBody::Empty));
}

#[test]
fn fake_http_large_file_requests_one_time_url_before_streaming_upload() {
    let fake = Arc::new(FakeHttp::scripted(vec![
        json_response(404, "{}"),
        json_response(200, r#"{"data":"http://fake/_ah/upload/once"}"#),
        json_response(200, "{}"),
        json_response(200, &report(0, 0)),
    ]));
    let client =
        VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake.clone()).unwrap();
    let fixture = fixture_dir();
    let path = temporary_file(&fixture, "large", &[]);
    File::options()
        .write(true)
        .open(&path)
        .unwrap()
        .set_len(32 * 1024 * 1024 + 1)
        .unwrap();
    let expected = VirusTotalClient::calculate_sha256(&path, &AtomicBool::new(false)).unwrap();
    let result =
        client.scan_file_with_upload(path.to_str().unwrap(), &expected, &AtomicBool::new(false));

    assert_eq!(result.status, VTScanStatus::Clean);
    let requests = fake.requests();
    assert_eq!(requests.len(), 4);
    assert!(requests[1].url.ends_with("/files/upload_url"));
    assert_eq!(requests[2].url, "http://fake/_ah/upload/once");
    assert!(matches!(requests[2].body, HttpBody::File { length, .. } if length > 32 * 1024 * 1024));
}

#[test]
fn strict_large_file_upload_rejects_untrusted_upload_urls() {
    let fixture = fixture_dir();
    let path = temporary_file(&fixture, "strict-large", &[]);
    File::options()
        .write(true)
        .open(&path)
        .unwrap()
        .set_len(32 * 1024 * 1024 + 1)
        .unwrap();
    let expected = VirusTotalClient::calculate_sha256(&path, &AtomicBool::new(false)).unwrap();
    for bad_url in [
        "https://evil.example/_ah/upload/once",
        "http://www.virustotal.com/_ah/upload/once",
        "https://www.virustotal.com:8443/_ah/upload/once",
        "https://user@www.virustotal.com/_ah/upload/once",
        "https://www.virustotal.com/_ah/upload/once?next=1",
        "https://www.virustotal.com/_ah/upload/once#fragment",
        "https://www.virustotal.com/api/v3/files/upload-here",
    ] {
        let fake = Arc::new(FakeHttp::scripted(vec![
            json_response(404, "{}"),
            json_response(200, &format!(r#"{{"data":"{bad_url}"}}"#)),
            json_response(200, "{}"),
        ]));
        let client = VirusTotalClient::with_transport(
            "a1",
            "https://www.virustotal.com/api/v3",
            fake.clone(),
        )
        .unwrap();
        let result = client.scan_file_with_upload(
            path.to_str().unwrap(),
            &expected,
            &AtomicBool::new(false),
        );
        assert_eq!(result.status, VTScanStatus::Error, "{bad_url}");
        assert_eq!(
            result.error_message.as_deref(),
            Some("Failed to obtain upload URL for large file"),
            "{bad_url}"
        );
        let requests = fake.requests();
        assert_eq!(requests.len(), 2, "no upload request for {bad_url}");
        assert!(requests
            .iter()
            .all(|request| matches!(request.body, HttpBody::Empty)));
    }
}

#[test]
fn fifo_is_rejected_without_blocking_or_contacting_transport() {
    let fake = Arc::new(FakeHttp::default());
    let client =
        VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake.clone()).unwrap();
    let fixture = fixture_dir();
    let path = fixture.path().join("sample.fifo");
    let path_c = CString::new(path.as_os_str().as_bytes()).unwrap();
    assert_eq!(unsafe { libc::mkfifo(path_c.as_ptr(), 0o600) }, 0);

    let result = client.scan_file(path.to_str().unwrap(), &AtomicBool::new(false));

    assert_eq!(result.status, VTScanStatus::Error);
    assert_eq!(
        result.error_message.as_deref(),
        Some("Path is not a regular file")
    );
    assert!(fake.requests().is_empty());
}

#[test]
fn cancelled_operation_never_uses_transport() {
    let fake = Arc::new(FakeHttp::default());
    let client =
        VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake.clone()).unwrap();
    let fixture = fixture_dir();
    let path = temporary_file(&fixture, "cancelled", b"cancelled");
    let result = client.scan_file(path.to_str().unwrap(), &AtomicBool::new(true));

    assert_eq!(result.status, VTScanStatus::Error);
    assert_eq!(result.error_message.as_deref(), Some("Scan cancelled"));
    assert!(fake.requests().is_empty());
}

#[test]
fn url_submission_polls_the_analysis_and_reports_url_engine_detections() {
    let fake = Arc::new(FakeHttp::scripted(vec![
        json_response(200, r#"{"data":{"id":"u-test-analysis-1"}}"#),
        json_response(
            200,
            r#"{"data":{"attributes":{"status":"completed","stats":{"malicious":1,"suspicious":1,"harmless":2,"undetected":3},"results":{"Example AV":{"category":"malicious","result":"phishing"},"Other AV":{"category":"suspicious","result":"suspicious"},"Clean AV":{"category":"harmless","result":"clean"}}}}}"#,
        ),
    ]));
    let client =
        VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake.clone()).unwrap();
    let url = "https://example.org/path?campaign=demo";
    let result = client.scan_url(url, &AtomicBool::new(false));

    assert_eq!(result.status, VTScanStatus::Detected);
    assert_eq!(result.url, url);
    assert_eq!(result.sha256, linux_defender_core::common::sha256_hex(url));
    assert_eq!(result.sha256.len(), 64);
    assert!(result.duration >= 0.0);
    assert_eq!(result.detections, 2);
    assert_eq!(result.total_engines, 7);
    assert_eq!(result.detection_details.len(), 2);
    assert_eq!(result.analysis_id.as_deref(), Some("u-test-analysis-1"));
    assert_eq!(
        result.analysis_url.as_deref(),
        Some("https://www.virustotal.com/gui/analysis/u-test-analysis-1")
    );
    let requests = fake.requests();
    assert_eq!(requests.len(), 2);
    assert_eq!(requests[0].url, "http://fake/api/v3/urls");
    assert!(matches!(&requests[0].body, HttpBody::Url(body) if body == url));
    assert_eq!(
        requests[1].url,
        "http://fake/api/v3/analyses/u-test-analysis-1"
    );
}

fn url_resolver_loopback(_host: &str, _port: u16) -> Result<Vec<std::net::IpAddr>, &'static str> {
    Ok(vec![std::net::IpAddr::V4(std::net::Ipv4Addr::LOCALHOST)])
}

fn url_resolver_failure(_host: &str, _port: u16) -> Result<Vec<std::net::IpAddr>, &'static str> {
    Err("resolver unavailable")
}

#[test]
fn url_submission_rejects_hostnames_that_resolve_private_or_do_not_resolve() {
    let fake = Arc::new(FakeHttp::default());
    let client = VirusTotalClient::with_test_transport_and_resolver(
        "a1",
        "http://fake/api/v3",
        fake.clone(),
        url_resolver_loopback,
    )
    .unwrap();
    let result = client.scan_url(
        "https://internal.example.test/secret",
        &AtomicBool::new(false),
    );
    assert_eq!(result.status, VTScanStatus::Error);
    assert!(result
        .error_message
        .as_deref()
        .is_some_and(|message| { message.contains("Private and local network addresses") }));
    assert!(fake.requests().is_empty());

    let fake = Arc::new(FakeHttp::default());
    let client = VirusTotalClient::with_test_transport_and_resolver(
        "a1",
        "http://fake/api/v3",
        fake.clone(),
        url_resolver_failure,
    )
    .unwrap();
    let result = client.scan_url(
        "https://unresolvable.example.test/",
        &AtomicBool::new(false),
    );
    assert_eq!(result.status, VTScanStatus::Error);
    assert!(fake.requests().is_empty());
}

#[test]
fn url_submission_rejects_credentials_and_non_web_schemes_before_network() {
    let fake = Arc::new(FakeHttp::default());
    let client =
        VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake.clone()).unwrap();

    for url in [
        "file:///etc/passwd",
        "https://user:secret@example.org/",
        "http://bad\nname/",
        // The remote service would fetch these from its own network; never
        // disclose an internal endpoint, even via a hostname.
        "http://localhost:8080/",
        "http://localhost./",
        "http://service.localhost/",
        "http://service.localhost./",
        "http://127.0.0.1/",
        "http://192.168.1.1/",
        "http://169.254.169.254/",
        "http://[::1]/",
        "http://[fc00::1]/",
    ] {
        let result = client.scan_url(url, &AtomicBool::new(false));
        assert_eq!(result.status, VTScanStatus::Error);
    }
    assert!(fake.requests().is_empty());
}

#[test]
fn url_error_hash_uses_the_normalized_url() {
    let fake = Arc::new(FakeHttp::scripted(vec![json_response(429, "{}")]));
    let client =
        VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake.clone()).unwrap();
    let raw = "HTTPS://Example.ORG:443/path?campaign=demo";
    let normalized = "https://example.org/path?campaign=demo";

    let result = client.scan_url(raw, &AtomicBool::new(false));

    assert_eq!(result.status, VTScanStatus::RateLimited);
    assert_eq!(result.url, normalized);
    assert_eq!(
        result.sha256,
        linux_defender_core::common::sha256_hex(normalized)
    );
    assert!(result.duration >= 0.0);
}

#[test]
fn lookup_only_reports_unknown_files_without_uploading_them() {
    let fake = Arc::new(FakeHttp::scripted(vec![json_response(404, "{}")]));
    let client =
        VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake.clone()).unwrap();
    let fixture = fixture_dir();
    let path = temporary_file(&fixture, "private", b"private bytes");

    let result = client.scan_file(path.to_str().unwrap(), &AtomicBool::new(false));

    assert_eq!(result.status, VTScanStatus::NotFound);
    assert_eq!(result.sha256.len(), 64);
    assert_eq!(
        result.permalink.as_deref(),
        Some(format!("https://www.virustotal.com/gui/file/{}", result.sha256).as_str())
    );
    let requests = fake.requests();
    assert_eq!(requests.len(), 1);
    assert!(matches!(requests[0].body, HttpBody::Empty));
}

#[test]
fn upload_is_refused_when_the_reviewed_hash_does_not_match() {
    let fake = Arc::new(FakeHttp::default());
    let client =
        VirusTotalClient::with_test_transport("a1", "http://fake/api/v3", fake.clone()).unwrap();
    let fixture = fixture_dir();
    let path = temporary_file(&fixture, "consent", b"consent sample");
    let wrong = "0".repeat(64);

    let result =
        client.scan_file_with_upload(path.to_str().unwrap(), &wrong, &AtomicBool::new(false));

    assert_eq!(result.status, VTScanStatus::Error);
    assert_eq!(
        result.error_message.as_deref(),
        Some("File changed before upload")
    );
    assert!(fake.requests().is_empty());
}
