//! Small networking helpers shared by the online-inspection transports.

use std::thread;
use std::time::Duration;

/// The desktop proxy resolver's answer, reduced to what an HTTP client can use.
#[derive(Debug, Clone, PartialEq, Eq)]
pub(crate) enum ProxyRoute {
    Direct,
    Http(String),
    /// The desktop asks for a proxy this client cannot speak; never fall back to direct.
    Unsupported,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum ProxyLookupError {
    Connection,
    Other,
}

/// The variables reqwest reads for HTTPS requests.
pub(crate) fn environment_proxy_configured() -> bool {
    ["HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"]
        .into_iter()
        .any(|name| std::env::var_os(name).is_some_and(|value| !value.is_empty()))
}

/// Asks the desktop proxy resolver on a helper thread, so a stuck PAC script or
/// portal call ends after `limit` (the request timeout, itself capped by the scan
/// deadline). A failed or late answer is a connection failure, never a direct
/// connection.
pub(crate) fn desktop_route(url: &str, limit: Duration) -> Result<ProxyRoute, ProxyLookupError> {
    let cancellable = gio::Cancellable::new();
    let (sender, receiver) = std::sync::mpsc::channel();
    let url = url.to_owned();
    let worker_cancellable = cancellable.clone();
    thread::Builder::new()
        .name("linux-defender-proxy-lookup".into())
        .spawn(move || {
            use gio::prelude::ProxyResolverExt;
            let resolver = gio::ProxyResolver::default();
            let answer = if resolver.is_supported() {
                resolver
                    .lookup(&url, Some(&worker_cancellable))
                    .map(|uris| uris.iter().map(ToString::to_string).collect())
                    .map_err(|_| ())
            } else {
                Ok(Vec::new())
            };
            let _ = sender.send(answer);
        })
        .map_err(|_| ProxyLookupError::Other)?;
    match receiver.recv_timeout(limit) {
        Ok(Ok(uris)) => Ok(proxy_route(uris.iter().map(String::as_str))),
        Ok(Err(())) => Err(ProxyLookupError::Connection),
        Err(_) => {
            gio::prelude::CancellableExt::cancel(&cancellable);
            Err(ProxyLookupError::Connection)
        }
    }
}

/// Reads a resolver answer in its order of preference: the first `direct://` or
/// HTTP(S) entry wins. SOCKS entries are skipped because the client has no SOCKS
/// support; an answer with no usable entry must not silently go direct.
pub(crate) fn proxy_route<'a>(uris: impl IntoIterator<Item = &'a str>) -> ProxyRoute {
    let mut any = false;
    for uri in uris {
        any = true;
        let Some((scheme, _)) = uri.split_once("://") else {
            continue;
        };
        if scheme.eq_ignore_ascii_case("direct") {
            return ProxyRoute::Direct;
        }
        if scheme.eq_ignore_ascii_case("http") || scheme.eq_ignore_ascii_case("https") {
            return ProxyRoute::Http(uri.to_owned());
        }
    }
    if any {
        ProxyRoute::Unsupported
    } else {
        ProxyRoute::Direct
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn desktop_answer_is_used_in_order_of_preference() {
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
    fn a_socks_only_answer_is_never_bypassed() {
        assert_eq!(
            proxy_route(["socks5://proxy.example:1080"]),
            ProxyRoute::Unsupported
        );
        assert_eq!(proxy_route(["garbage"]), ProxyRoute::Unsupported);
    }
}
