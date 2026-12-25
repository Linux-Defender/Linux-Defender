use linux_defender_core::credentials::{attributes, Account, URLSCAN_API_KEY};
use linux_defender_core::urlscan::{
    validate_url, HttpResponse, HttpTransport, UrlscanClient, Visibility, URLSCAN_API_URL,
};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};

type CapturedSubmissions = Arc<Mutex<Vec<(String, String, Visibility)>>>;

#[derive(Clone)]
struct FakeHttp {
    captured: CapturedSubmissions,
    response: HttpResponse,
}

impl HttpTransport for FakeHttp {
    fn submit(
        &self,
        api_key: &str,
        url: &str,
        visibility: Visibility,
    ) -> Result<HttpResponse, String> {
        self.captured
            .lock()
            .unwrap()
            .push((api_key.to_owned(), url.to_owned(), visibility));
        Ok(self.response.clone())
    }
}

fn fake(response: &str, status: u16) -> (FakeHttp, CapturedSubmissions) {
    let captured = Arc::new(Mutex::new(Vec::new()));
    (
        FakeHttp {
            captured: Arc::clone(&captured),
            response: HttpResponse {
                status,
                body: response.as_bytes().to_vec(),
            },
        },
        captured,
    )
}

#[test]
fn validates_http_urls_and_rejects_credentials_and_non_web_schemes() {
    assert_eq!(
        validate_url(" https://example.test/path?q=token ")
            .unwrap()
            .as_str(),
        "https://example.test/path?q=token"
    );
    for invalid in [
        "",
        "not a URL",
        "file:///etc/passwd",
        "https://user:password@example.test/",
        "https://example.test/\nmalformed",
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
        assert!(validate_url(invalid).is_err(), "accepted {invalid:?}");
    }
}

#[test]
fn submission_sends_selected_visibility_and_builds_only_the_official_result_url() {
    let (transport, captured) = fake(
        r#"{"uuid":"68e26c59-2eae-437b-aeb1-cf750fafe7d7","visibility":"private"}"#,
        200,
    );
    let client = UrlscanClient::with_transport("test-api-key", Box::new(transport)).unwrap();
    let result = client
        .submit(
            "https://example.test/account?session=secret",
            Visibility::Private,
        )
        .unwrap();

    assert_eq!(
        URLSCAN_API_URL, "https://urlscan.io/api/v1/scan",
        "submissions must go to the official HTTPS API"
    );
    assert_eq!(result.visibility, Visibility::Private);
    assert_eq!(
        result.result_url,
        "https://urlscan.io/result/68e26c59-2eae-437b-aeb1-cf750fafe7d7/"
    );
    assert_eq!(
        result.sha256,
        linux_defender_core::common::sha256_hex(&result.url)
    );
    assert_eq!(result.sha256.len(), 64);
    assert!(result.duration >= 0.0);
    assert_eq!(
        *captured.lock().unwrap(),
        vec![(
            "test-api-key".into(),
            "https://example.test/account?session=secret".into(),
            Visibility::Private,
        )]
    );
}

#[test]
fn submission_identity_hash_uses_the_normalized_url() {
    let (transport, _) = fake(
        r#"{"uuid":"68e26c59-2eae-437b-aeb1-cf750fafe7d7","visibility":"private"}"#,
        200,
    );
    let client = UrlscanClient::with_transport("test-api-key", Box::new(transport)).unwrap();
    let result = client
        .submit("HTTPS://Example.TEST:443/path", Visibility::Private)
        .unwrap();

    assert_eq!(result.url, "https://example.test/path");
    assert_eq!(
        result.sha256,
        linux_defender_core::common::sha256_hex("https://example.test/path")
    );
    assert_eq!(result.sha256.len(), 64);
    assert!(result.duration >= 0.0);
}

#[test]
fn rejects_http_errors_and_malformed_scan_identifiers() {
    let (rate_limited, _) = fake("{}", 429);
    let client = UrlscanClient::with_transport("test-api-key", Box::new(rate_limited)).unwrap();
    assert!(client
        .submit("https://example.test", Visibility::Private)
        .unwrap_err()
        .contains("rate limit"));

    let (malformed, _) = fake(r#"{"uuid":"not-a-uuid"}"#, 200);
    let client = UrlscanClient::with_transport("test-api-key", Box::new(malformed)).unwrap();
    assert!(client
        .submit("https://example.test", Visibility::Private)
        .unwrap_err()
        .contains("invalid scan identifier"));
}

#[test]
fn empty_api_keys_are_rejected_and_secret_settings_are_never_returned_to_the_ui() {
    assert!(UrlscanClient::with_transport(" ", Box::new(fake("{}", 200).0)).is_err());
    assert_eq!(Account::UrlscanApiKey.username(), URLSCAN_API_KEY);
    assert_eq!(
        attributes(Account::UrlscanApiKey)["username"],
        URLSCAN_API_KEY
    );
    let settings = serde_json::json!({
        "urlscan_api_key": "never-return-this",
        "other_setting": true
    });
    let frontend = linux_defender_core::settings::frontend_settings(settings);
    assert!(frontend.get("urlscan_api_key").is_none());
    assert_eq!(frontend["other_setting"], true);
}

fn resolves_to_loopback(_host: &str, _port: u16) -> Result<Vec<std::net::IpAddr>, &'static str> {
    Ok(vec![std::net::IpAddr::V4(std::net::Ipv4Addr::LOCALHOST)])
}

fn resolves_to_public(_host: &str, _port: u16) -> Result<Vec<std::net::IpAddr>, &'static str> {
    Ok(vec![std::net::IpAddr::V4(std::net::Ipv4Addr::new(
        93, 184, 216, 34,
    ))])
}

fn resolution_fails(_host: &str, _port: u16) -> Result<Vec<std::net::IpAddr>, &'static str> {
    Err("resolver unavailable")
}

#[test]
fn submission_rejects_hostnames_resolving_to_private_addresses_before_network() {
    let (transport, captured) = fake(r#"{"uuid":"68e26c59-2eae-437b-aeb1-cf750fafe7d7"}"#, 200);
    let client = UrlscanClient::with_transport_and_resolver(
        "test-api-key",
        Box::new(transport),
        resolves_to_loopback,
    )
    .unwrap();
    let error = client
        .submit("https://internal.example.test/secret", Visibility::Private)
        .unwrap_err();
    assert!(
        error.contains("Private and local network addresses"),
        "{error}"
    );
    assert!(captured.lock().unwrap().is_empty());

    let (transport, captured) = fake("{}", 200);
    let client = UrlscanClient::with_transport_and_resolver(
        "test-api-key",
        Box::new(transport),
        resolution_fails,
    )
    .unwrap();
    assert!(client
        .submit("https://unresolvable.example.test/", Visibility::Private)
        .is_err());
    assert!(captured.lock().unwrap().is_empty());
}

#[test]
fn submission_accepts_hostnames_resolving_to_public_addresses() {
    let (transport, captured) = fake(r#"{"uuid":"68e26c59-2eae-437b-aeb1-cf750fafe7d7"}"#, 200);
    let client = UrlscanClient::with_transport_and_resolver(
        "test-api-key",
        Box::new(transport),
        resolves_to_public,
    )
    .unwrap();
    let result = client
        .submit("https://example.test/", Visibility::Private)
        .unwrap();
    assert_eq!(result.uuid, "68e26c59-2eae-437b-aeb1-cf750fafe7d7");
    assert_eq!(captured.lock().unwrap().len(), 1);
}

struct CancelOnSubmit {
    cancelled: Arc<AtomicBool>,
    captured: CapturedSubmissions,
}

impl HttpTransport for CancelOnSubmit {
    fn submit(
        &self,
        api_key: &str,
        url: &str,
        visibility: Visibility,
    ) -> Result<HttpResponse, String> {
        self.captured
            .lock()
            .unwrap()
            .push((api_key.to_owned(), url.to_owned(), visibility));
        self.cancelled.store(true, Ordering::Release);
        Ok(HttpResponse {
            status: 200,
            body: br#"{"uuid":"68e26c59-2eae-437b-aeb1-cf750fafe7d7"}"#.to_vec(),
        })
    }
}

#[test]
fn cancellation_stops_a_urlscan_submission_before_and_after_network() {
    let (transport, captured) = fake(r#"{"uuid":"68e26c59-2eae-437b-aeb1-cf750fafe7d7"}"#, 200);
    let client = UrlscanClient::with_transport("test-api-key", Box::new(transport)).unwrap();
    let cancelled = AtomicBool::new(true);
    let error = client
        .submit_cancellable("https://example.test/", Visibility::Private, &cancelled)
        .unwrap_err();
    assert!(error.contains("Scan cancelled"), "{error}");
    assert!(captured.lock().unwrap().is_empty());

    let cancelled = Arc::new(AtomicBool::new(false));
    let captured = Arc::new(Mutex::new(Vec::new()));
    let client = UrlscanClient::with_transport(
        "test-api-key",
        Box::new(CancelOnSubmit {
            cancelled: Arc::clone(&cancelled),
            captured: Arc::clone(&captured),
        }),
    )
    .unwrap();
    let error = client
        .submit_cancellable("https://example.test/", Visibility::Private, &cancelled)
        .unwrap_err();
    assert!(error.contains("Scan cancelled"), "{error}");
    assert_eq!(captured.lock().unwrap().len(), 1);
}
