//! Small networking helpers shared by the online-inspection transports.

use std::net::{IpAddr, ToSocketAddrs};
use std::thread;
use std::time::Duration;
use url::Url;

pub(crate) const PRIVATE_URL_ERROR: &str =
    "Private and local network addresses cannot be submitted";
pub(crate) type HostResolver = fn(&str, u16) -> Result<Vec<IpAddr>, &'static str>;

/// Resolves a submitted URL host once, using the local system resolver. Any
/// resolved address that is loopback, private, link-local, multicast or
/// otherwise non-public rejects the URL before it is sent to an online service.
/// Resolution failure is closed too: an unverifiable host is not submitted.
pub(crate) fn system_resolve_host(host: &str, port: u16) -> Result<Vec<IpAddr>, &'static str> {
    let addresses = (host, port)
        .to_socket_addrs()
        .map_err(|_| PRIVATE_URL_ERROR)?
        .map(|address| address.ip())
        .collect::<Vec<_>>();
    if addresses.is_empty() {
        return Err(PRIVATE_URL_ERROR);
    }
    Ok(addresses)
}

pub(crate) fn is_non_public_ip(ip: IpAddr) -> bool {
    match ip {
        IpAddr::V4(v4) => {
            let octets = v4.octets();
            v4.is_loopback()
                || v4.is_private()
                || v4.is_link_local()
                || v4.is_unspecified()
                || v4.is_broadcast()
                || v4.is_multicast()
                || v4.is_documentation()
                || (octets[0] == 100 && (64..=127).contains(&octets[1]))
                || (octets[0] == 198 && (18..=19).contains(&octets[1]))
        }
        IpAddr::V6(v6) => {
            v6.is_loopback()
                || v6.is_unspecified()
                || v6.is_unique_local()
                || v6.is_unicast_link_local()
                || v6.is_multicast()
                || v6
                    .to_ipv4()
                    .is_some_and(|mapped| is_non_public_ip(IpAddr::V4(mapped)))
        }
    }
}

pub(crate) fn validate_public_resolution(
    url: &Url,
    resolver: HostResolver,
) -> Result<(), &'static str> {
    match url.host() {
        Some(url::Host::Ipv4(v4)) => {
            return if is_non_public_ip(IpAddr::V4(v4)) {
                Err(PRIVATE_URL_ERROR)
            } else {
                Ok(())
            };
        }
        Some(url::Host::Ipv6(v6)) => {
            return if is_non_public_ip(IpAddr::V6(v6)) {
                Err(PRIVATE_URL_ERROR)
            } else {
                Ok(())
            };
        }
        _ => {}
    }
    let host = url.host_str().ok_or(PRIVATE_URL_ERROR)?;
    let port = url.port_or_known_default().ok_or(PRIVATE_URL_ERROR)?;
    let addresses = resolver(host, port).map_err(|_| PRIVATE_URL_ERROR)?;
    if addresses.is_empty() || addresses.iter().any(|ip| is_non_public_ip(*ip)) {
        return Err(PRIVATE_URL_ERROR);
    }
    Ok(())
}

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
