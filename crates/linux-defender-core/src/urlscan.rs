use crate::common::sha256_hex;
use crate::credentials::{Account, CredentialStatus, CredentialStore};
use crate::i18n::translate as tr;
use crate::net::{desktop_route, environment_proxy_configured, ProxyLookupError, ProxyRoute};
use crate::{AppResult, Context};
use reqwest::blocking::Client;
use reqwest::redirect::Policy;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};
use url::Url;
use uuid::Uuid;

pub const URLSCAN_API_URL: &str = "https://urlscan.io/api/v1/scan";
const URLSCAN_TIMEOUT: Duration = Duration::from_secs(30);
const URLSCAN_MAX_URL_BYTES: usize = 8192;
const PROXY_LOOKUP_TIMEOUT: Duration = Duration::from_secs(10);
const URLSCAN_CONNECTION_FAILED: &str = "Could not connect to urlscan. If your network requires a proxy, set it in the system proxy settings or in HTTPS_PROXY.";
const URLSCAN_PROXY_UNSUPPORTED: &str = "The system proxy settings only offer a SOCKS proxy, which urlscan lookups cannot use. Configure an HTTP proxy or set HTTPS_PROXY.";

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Visibility {
    Private,
    Unlisted,
    Public,
}

impl Visibility {
    fn as_str(self) -> &'static str {
        match self {
            Self::Private => "private",
            Self::Unlisted => "unlisted",
            Self::Public => "public",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Submission {
    pub uuid: String,
    pub url: String,
    pub visibility: Visibility,
    pub result_url: String,
    pub sha256: String,
    pub duration: f64,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HttpResponse {
    pub status: u16,
    pub body: Vec<u8>,
}

pub trait HttpTransport: Send + Sync {
    fn submit(
        &self,
        api_key: &str,
        url: &str,
        visibility: Visibility,
    ) -> Result<HttpResponse, String>;
}

struct ReqwestTransport {
    /// HTTPS_PROXY or ALL_PROXY is set; reqwest then routes every request itself.
    environment_proxy: bool,
}

impl ReqwestTransport {
    fn new() -> Self {
        Self {
            environment_proxy: environment_proxy_configured(),
        }
    }

    // reqwest applies HTTPS_PROXY, ALL_PROXY and NO_PROXY itself. Without them,
    // follow the desktop proxy (GNOME settings, or the proxy portal inside Flatpak).
    // TLS still ends at urlscan and only trusts the bundled web roots.
    fn client_for(&self, url: &str) -> Result<Client, String> {
        let mut builder = Client::builder()
            .redirect(Policy::none())
            .user_agent(concat!("LinuxDefender/", env!("CARGO_PKG_VERSION")));
        if !self.environment_proxy {
            match desktop_route(url, PROXY_LOOKUP_TIMEOUT).map_err(|error| match error {
                ProxyLookupError::Connection | ProxyLookupError::Other => URLSCAN_CONNECTION_FAILED,
            })? {
                ProxyRoute::Direct => builder = builder.no_proxy(),
                ProxyRoute::Http(proxy) => {
                    builder = builder
                        .proxy(reqwest::Proxy::all(proxy).map_err(|_| URLSCAN_CONNECTION_FAILED)?);
                }
                ProxyRoute::Unsupported => return Err(URLSCAN_PROXY_UNSUPPORTED.to_owned()),
            }
        }
        builder
            .build()
            .map_err(|_| "Unable to initialize urlscan connection".to_owned())
    }
}

impl HttpTransport for ReqwestTransport {
    fn submit(
        &self,
        api_key: &str,
        url: &str,
        visibility: Visibility,
    ) -> Result<HttpResponse, String> {
        let started = Instant::now();
        let client = self.client_for(URLSCAN_API_URL)?;
        let timeout = URLSCAN_TIMEOUT
            .checked_sub(started.elapsed())
            .filter(|left| !left.is_zero())
            .ok_or_else(|| "urlscan request timed out".to_owned())?;
        let response = client
            .post(URLSCAN_API_URL)
            .timeout(timeout)
            .header("API-Key", api_key)
            .json(&json!({ "url": url, "visibility": visibility.as_str() }))
            .send()
            .map_err(|error| {
                if error.is_timeout() {
                    "urlscan request timed out".to_owned()
                } else {
                    URLSCAN_CONNECTION_FAILED.to_owned()
                }
            })?;
        let status = response.status().as_u16();
        use std::io::Read;
        let mut bytes = Vec::new();
        response
            .take((1024 * 1024 + 1) as u64)
            .read_to_end(&mut bytes)
            .map_err(|_| "Unable to read urlscan response")?;
        if bytes.len() > 1024 * 1024 {
            return Err("urlscan response is too large".to_owned());
        }
        Ok(HttpResponse {
            status,
            body: bytes,
        })
    }
}

pub struct UrlscanClient {
    api_key: String,
    transport: Box<dyn HttpTransport>,
    resolver: Option<crate::net::HostResolver>,
}

impl UrlscanClient {
    pub fn new(api_key: &str) -> AppResult<Self> {
        if api_key.trim().is_empty() {
            return Err("urlscan API key is not configured".into());
        }
        Ok(Self {
            api_key: api_key.to_owned(),
            transport: Box::new(ReqwestTransport::new()),
            resolver: Some(crate::net::system_resolve_host),
        })
    }

    pub fn with_transport(api_key: &str, transport: Box<dyn HttpTransport>) -> AppResult<Self> {
        if api_key.trim().is_empty() {
            return Err("urlscan API key is not configured".into());
        }
        Ok(Self {
            api_key: api_key.to_owned(),
            transport,
            resolver: None,
        })
    }

    pub fn with_transport_and_resolver(
        api_key: &str,
        transport: Box<dyn HttpTransport>,
        resolver: crate::net::HostResolver,
    ) -> AppResult<Self> {
        if api_key.trim().is_empty() {
            return Err("urlscan API key is not configured".into());
        }
        Ok(Self {
            api_key: api_key.to_owned(),
            transport,
            resolver: Some(resolver),
        })
    }

    pub fn submit(&self, input: &str, visibility: Visibility) -> AppResult<Submission> {
        self.submit_cancellable(input, visibility, &AtomicBool::new(false))
    }

    pub fn submit_cancellable(
        &self,
        input: &str,
        visibility: Visibility,
        cancelled: &AtomicBool,
    ) -> AppResult<Submission> {
        let started = Instant::now();
        let url = validate_url(input)?;
        if cancelled.load(Ordering::Acquire) {
            return Err("Scan cancelled".into());
        }
        if let Some(resolver) = self.resolver {
            crate::net::validate_public_resolution(&url, resolver).map_err(str::to_owned)?;
        }
        if cancelled.load(Ordering::Acquire) {
            return Err("Scan cancelled".into());
        }
        let response = self
            .transport
            .submit(&self.api_key, url.as_str(), visibility)?;
        if cancelled.load(Ordering::Acquire) {
            return Err("Scan cancelled".into());
        }
        if !(200..300).contains(&response.status) {
            return Err(match response.status {
                401 | 403 => "urlscan rejected the API key or its permissions".into(),
                429 => "urlscan rate limit reached; try again later".into(),
                status => format!("urlscan returned HTTP {status}"),
            });
        }
        let accepted: AcceptedResponse = serde_json::from_slice(&response.body)
            .map_err(|_| "urlscan returned an invalid response")?;
        let uuid = Uuid::parse_str(&accepted.uuid)
            .map_err(|_| "urlscan returned an invalid scan identifier")?
            .to_string();
        let visibility = accepted.visibility.unwrap_or(visibility);
        let normalized = url.to_string();
        Ok(Submission {
            result_url: format!("https://urlscan.io/result/{uuid}/"),
            uuid,
            sha256: sha256_hex(&normalized),
            duration: started.elapsed().as_secs_f64(),
            url: normalized,
            visibility,
        })
    }
}

#[derive(Deserialize)]
struct AcceptedResponse {
    uuid: String,
    visibility: Option<Visibility>,
}

pub fn validate_url(input: &str) -> AppResult<Url> {
    let input = input.trim();
    if input.is_empty()
        || input.len() > URLSCAN_MAX_URL_BYTES
        || input.chars().any(char::is_control)
    {
        return Err("Enter a valid HTTP or HTTPS URL".into());
    }
    let url = Url::parse(input).map_err(|_| "Enter a valid HTTP or HTTPS URL")?;
    if !matches!(url.scheme(), "http" | "https")
        || url.host_str().is_none()
        || !url.username().is_empty()
        || url.password().is_some()
    {
        return Err("URL must use HTTP or HTTPS and cannot contain login credentials".into());
    }
    // The remote service fetches this URL from its own network; a literal
    // private address or a local hostname would disclose an internal endpoint.
    if let Some(host) = url.host_str() {
        let lower = host.trim_end_matches('.').to_ascii_lowercase();
        if lower == "localhost" || lower.ends_with(".localhost") || lower == "::1" {
            return Err("Private and local network addresses cannot be submitted".into());
        }
    }
    if let Some(ip) = match url.host() {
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
            return Err("Private and local network addresses cannot be submitted".into());
        }
    }
    Ok(url)
}

pub fn dispatch(ctx: &Context, action: &str, args: Value) -> AppResult<Value> {
    match action {
        "key_status" => {
            serde_json::to_value(CredentialStore::new(ctx).status(Account::UrlscanApiKey)?)
                .map_err(|_| "Unable to serialize urlscan key status".into())
        }
        "key_save" => {
            let key = required_string(&args, "key")?;
            let store = CredentialStore::new(ctx);
            let write = store.set(Account::UrlscanApiKey, key)?;
            let info = store.status(Account::UrlscanApiKey)?;
            Ok(json!({
                "present": info.present,
                "backend": info.backend,
                "status": info.status,
                "masked": info.masked,
                "message": write.warning.unwrap_or_else(|| {
                    // Translators: Keep `urlscan` unchanged; it is a product name.
                    tr(ctx, "urlscan API key saved")
                }),
            }))
        }
        "key_delete" => {
            let deleted = CredentialStore::new(ctx).delete(Account::UrlscanApiKey)?;
            let info = CredentialStore::new(ctx).status(Account::UrlscanApiKey)?;
            Ok(json!({
                "present": info.present,
                "backend": info.backend,
                "status": info.status,
                "masked": info.masked,
                "message": if deleted {
                    // Translators: Keep `urlscan` unchanged; it is a product name.
                    tr(ctx, "urlscan API key deleted")
                } else {
                    // Translators: Keep `urlscan` unchanged; it is a product name.
                    if matches!(info.status, CredentialStatus::Locked | CredentialStatus::Unavailable) {
                        tr(ctx, "Keyring is unavailable; the stored key could not be checked")
                    } else {
                        tr(ctx, "No urlscan API key was configured")
                    }
                },
            }))
        }
        "submit" => {
            let url = required_string(&args, "url")?;
            let visibility = args
                .get("visibility")
                .and_then(Value::as_str)
                .and_then(|value| serde_json::from_value(json!(value)).ok())
                .ok_or_else(|| "Choose a valid urlscan visibility".to_owned())?;
            let id = args
                .get("id")
                .and_then(Value::as_str)
                .filter(|id| !id.is_empty())
                .map(str::to_owned)
                .unwrap_or_else(|| format!("urlscan-{}", Uuid::new_v4()));
            let job = ctx.job(&id)?;
            let key = CredentialStore::new(ctx)
                .get(Account::UrlscanApiKey)?
                .ok_or_else(|| {
                    "Set a personal urlscan API key before submitting a URL".to_owned()
                })?;
            let started = Instant::now();
            let hash = validate_url(url).ok().map(|url| sha256_hex(url.as_str()));
            let result =
                match UrlscanClient::new(&key)?.submit_cancellable(url, visibility, &job.cancelled)
                {
                    Ok(result) => {
                        save_submission_log(ctx, &result);
                        result
                    }
                    Err(error) => {
                        let localized = localize_submit_error(ctx, error);
                        if let Some(sha256) = hash {
                            save_submission_failure_log(
                                ctx,
                                &sha256,
                                started.elapsed().as_secs_f64(),
                                &localized,
                            );
                        }
                        ctx.emit(
                            "urlscan-complete",
                            json!({"id": id, "result": Value::Null, "error": localized.clone()}),
                        );
                        return Err(localized);
                    }
                };
            ctx.emit(
                "urlscan-complete",
                json!({"id": id, "result": serde_json::to_value(&result).unwrap_or(Value::Null)}),
            );
            serde_json::to_value(result).map_err(|_| "Unable to serialize urlscan result".into())
        }
        "cancel" => {
            let id = required_string(&args, "id")?;
            Ok(json!({"cancelled": ctx.cancel(id)}))
        }
        _ => Err(format!("Unknown urlscan action: {action}")),
    }
}

fn save_submission_log(ctx: &Context, result: &Submission) {
    let visibility = result.visibility.as_str();
    let details = [
        tr(ctx, "Visibility: {visibility}").replace("{visibility}", visibility),
        format!("UUID: {}", result.uuid),
    ]
    .join("\n");
    let _ = crate::logs::save(
        ctx,
        json!({
            "type": "urlscan",
            "status": "success",
            "summary": tr(ctx, "urlscan: Submission accepted"),
            "details": details,
            "path": Value::Null,
            "sha256": result.sha256,
            "duration": result.duration,
            "scheduled": false,
        }),
    );
}

fn save_submission_failure_log(ctx: &Context, sha256: &str, duration: f64, error: &str) {
    let _ = crate::logs::save(
        ctx,
        json!({
            "type": "urlscan",
            "status": "error",
            "summary": tr(ctx, "urlscan: Submission failed"),
            "details": tr(ctx, "Error: {error}").replace("{error}", error),
            "path": Value::Null,
            "sha256": sha256,
            "duration": duration,
            "scheduled": false,
        }),
    );
}

fn localize_submit_error(ctx: &Context, error: String) -> String {
    match error.as_str() {
        "Enter a valid HTTP or HTTPS URL" => {
            // Translators: Keep HTTP and HTTPS unchanged; they are URL schemes.
            tr(ctx, "Enter a valid HTTP or HTTPS URL")
        }
        "URL must use HTTP or HTTPS and cannot contain login credentials" => {
            // Translators: Keep HTTP and HTTPS unchanged; they are URL schemes.
            tr(
                ctx,
                "URL must use HTTP or HTTPS and cannot contain login credentials",
            )
        }
        "Private and local network addresses cannot be submitted" => tr(
            ctx,
            "Private and local network addresses cannot be submitted",
        ),
        "Scan cancelled" => tr(ctx, "Scan cancelled"),
        "urlscan response is too large" => tr(ctx, "urlscan response is too large"),
        URLSCAN_CONNECTION_FAILED => tr(
            ctx,
            // Translators: Keep HTTPS_PROXY unchanged; it is the name of an environment variable.
            "Could not connect to urlscan. If your network requires a proxy, set it in the system proxy settings or in HTTPS_PROXY.",
        ),
        URLSCAN_PROXY_UNSUPPORTED => tr(
            ctx,
            // Translators: Keep HTTPS_PROXY unchanged; it is the name of an environment variable.
            "The system proxy settings only offer a SOCKS proxy, which urlscan lookups cannot use. Configure an HTTP proxy or set HTTPS_PROXY.",
        ),
        other => other.to_owned(),
    }
}

fn required_string<'a>(args: &'a Value, key: &str) -> AppResult<&'a str> {
    args.get(key)
        .and_then(Value::as_str)
        .filter(|value| !value.is_empty())
        .ok_or_else(|| format!("{key} is required"))
}

#[cfg(test)]
mod log_tests {
    use super::*;
    use crate::common::Paths;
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
    fn urlscan_logs_keep_url_hash_duration_visibility_and_never_the_raw_url() {
        let (_temp, ctx) = context();
        let raw_url = "https://example.org/private?token=secret";
        let result = Submission {
            uuid: "68e26c59-2eae-437b-aeb1-cf750fafe7d7".to_owned(),
            url: raw_url.to_owned(),
            visibility: Visibility::Private,
            result_url: "https://urlscan.io/result/68e26c59-2eae-437b-aeb1-cf750fafe7d7/"
                .to_owned(),
            sha256: sha256_hex(raw_url),
            duration: 0.8,
        };
        save_submission_log(&ctx, &result);
        save_submission_failure_log(&ctx, &result.sha256, 0.2, "Scan cancelled");

        let entries =
            crate::logs::dispatch(&ctx, "list", json!({"log_type": "urlscan"})).expect("list logs");
        let entries = entries.as_array().expect("log array");
        assert_eq!(entries.len(), 2);
        for entry in entries {
            assert_eq!(entry["type"], "urlscan");
            assert_eq!(entry["path"], Value::Null);
            assert_eq!(entry["scheduled"], false);
            assert_eq!(entry["file_name"], Value::Null);
            assert_eq!(entry["sha256"], sha256_hex(raw_url));
            assert_eq!(entry["sha256"].as_str().map(str::len), Some(64));
            let serialized = entry.to_string();
            assert!(!serialized.contains("example.org"), "{serialized}");
            assert!(!serialized.contains("token=secret"), "{serialized}");
        }
        let accepted = entries
            .iter()
            .find(|entry| entry["status"] == "success")
            .expect("accepted entry");
        assert_eq!(accepted["duration"], 0.8);
        assert!(accepted["details"]
            .as_str()
            .unwrap_or_default()
            .contains("Visibility: private"));
        let failed = entries
            .iter()
            .find(|entry| entry["status"] == "error")
            .expect("failure entry");
        assert_eq!(failed["duration"], 0.2);
    }
}
