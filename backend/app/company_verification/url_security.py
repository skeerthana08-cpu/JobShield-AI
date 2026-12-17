from dataclasses import dataclass
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import requests
from requests.adapters import HTTPAdapter


DEFAULT_TIMEOUT_SECONDS = 10
DEFAULT_MAX_REDIRECTS = 5
REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})
BLOCKED_HOSTNAMES = frozenset({"localhost", "localhost.localdomain"})
BLOCKED_HOSTNAME_SUFFIXES = (".localhost", ".local", ".internal")


class UnsafeURLError(ValueError):
    """Raised when a URL fails SSRF validation rules."""


class URLResolutionError(OSError):
    """Raised when a hostname cannot be resolved to any IP address."""


@dataclass(frozen=True)
class ValidatedTarget:
    """Validated URL metadata and pinned public IP addresses."""

    url: str
    scheme: str
    hostname: str
    port: int
    host_header: str
    pinned_ips: tuple[str, ...]


def _is_public_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True only when an IP (and any embedded IPv4) is globally routable."""
    if (
        not ip_obj.is_global
        or ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    ):
        return False

    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj.is_site_local:
            return False
        if ip_obj.ipv4_mapped is not None and not _is_public_ip(ip_obj.ipv4_mapped):
            return False
        if ip_obj.sixtofour is not None and not _is_public_ip(ip_obj.sixtofour):
            return False
        if ip_obj.teredo is not None:
            for teredo_ip in ip_obj.teredo:
                if not _is_public_ip(teredo_ip):
                    return False

    return True


def _validate_ip_string(raw_ip: str) -> str:
    """Parse and validate a single IP string, rejecting zone IDs and unsafe ranges."""
    if "%" in raw_ip:
        raise UnsafeURLError("Scoped IPv6 addresses with zone IDs are not allowed")

    try:
        ip_obj = ipaddress.ip_address(raw_ip)
    except ValueError as exc:
        raise UnsafeURLError("Invalid IP address in DNS response") from exc

    if not _is_public_ip(ip_obj):
        raise UnsafeURLError("Target resolves to a restricted or non-public IP address")

    return str(ip_obj)


def _is_blocked_hostname(hostname: str) -> bool:
    normalized = hostname.rstrip(".").lower()
    if not normalized:
        return True
    if normalized in BLOCKED_HOSTNAMES:
        return True
    return normalized.endswith(BLOCKED_HOSTNAME_SUFFIXES)


def resolve_and_validate_ips(hostname: str, port: int) -> tuple[str, ...]:
    """Resolve hostname once and ensure every returned IP address is publicly routable."""
    try:
        addrinfo_list = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise URLResolutionError(f"Could not resolve hostname: {hostname}") from exc

    if not addrinfo_list:
        raise URLResolutionError(f"No IP addresses returned for hostname: {hostname}")

    validated_ips: list[str] = []
    seen: set[str] = set()

    for entry in addrinfo_list:
        sockaddr = entry[4]
        if not sockaddr:
            continue
        raw_ip = sockaddr[0]
        clean_ip = _validate_ip_string(raw_ip)
        if clean_ip not in seen:
            seen.add(clean_ip)
            validated_ips.append(clean_ip)

    if not validated_ips:
        raise URLResolutionError(f"No usable IP addresses for hostname: {hostname}")

    return tuple(validated_ips)


def validate_and_resolve_url(url: str) -> ValidatedTarget:
    """Validate URL syntax, reject credentials/unsafe hosts, and pin public IPs."""
    if not isinstance(url, str) or not url.strip():
        raise UnsafeURLError("Invalid URL")

    if any(ch.isspace() or ord(ch) < 32 for ch in url):
        raise UnsafeURLError("URL contains invalid whitespace or control characters")

    parsed = urlparse(url)
    scheme = (parsed.scheme or "").lower()
    if scheme not in {"http", "https"}:
        raise UnsafeURLError("Only HTTP and HTTPS URLs are supported")

    if parsed.username is not None or parsed.password is not None:
        raise UnsafeURLError("URLs with embedded credentials are not allowed")

    hostname = parsed.hostname
    if not hostname:
        raise UnsafeURLError("URL is missing a valid hostname")

    try:
        port = parsed.port or (443 if scheme == "https" else 80)
    except ValueError as exc:
        raise UnsafeURLError("URL contains an invalid port") from exc

    if not (1 <= port <= 65535):
        raise UnsafeURLError("URL port is out of valid range")

    if _is_blocked_hostname(hostname):
        raise UnsafeURLError("Local or internal hostnames are not allowed")

    # Reject literal non-public IP addresses before performing any DNS call.
    try:
        literal_ip = ipaddress.ip_address(hostname)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        pinned_ips = (_validate_ip_string(str(literal_ip)),)
    else:
        pinned_ips = resolve_and_validate_ips(hostname, port)

    return ValidatedTarget(
        url=url,
        scheme=scheme,
        hostname=hostname,
        port=port,
        host_header=parsed.netloc,
        pinned_ips=pinned_ips,
    )


class _PinnedIPHTTPAdapter(HTTPAdapter):
    """HTTPAdapter that connects to a pre-validated IP while preserving TLS SNI/cert verification."""

    def __init__(self, pinned_ip: str, original_hostname: str, **kwargs):
        self.pinned_ip = pinned_ip
        self.original_hostname = original_hostname
        super().__init__(**kwargs)

    def build_connection_pool_key_attributes(self, request, verify, cert=None):
        host_params, pool_kwargs = super().build_connection_pool_key_attributes(
            request, verify, cert
        )
        host_params["host"] = self.pinned_ip
        if host_params.get("scheme") == "https":
            pool_kwargs["server_hostname"] = self.original_hostname
            pool_kwargs["assert_hostname"] = self.original_hostname
        return host_params, pool_kwargs


def _perform_pinned_get(
    target: ValidatedTarget,
    headers: dict[str, str],
    timeout: int,
) -> requests.Response:
    """Execute a single non-redirecting GET request pinned to validated public IP(s)."""
    hop_headers = {**headers, "Host": target.host_header}
    last_error: requests.RequestException | None = None

    for pinned_ip in target.pinned_ips:
        session = requests.Session()
        session.trust_env = False
        adapter = _PinnedIPHTTPAdapter(
            pinned_ip=pinned_ip,
            original_hostname=target.hostname,
        )
        session.mount("http://", adapter)
        session.mount("https://", adapter)

        try:
            return session.get(
                target.url,
                headers=hop_headers,
                timeout=timeout,
                allow_redirects=False,
            )
        except requests.Timeout:
            raise
        except requests.RequestException as exc:
            last_error = exc
        finally:
            session.close()

    if last_error is not None:
        raise last_error
    raise requests.RequestException("No validated IP addresses available")


def safe_http_get(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    max_redirects: int = DEFAULT_MAX_REDIRECTS,
) -> requests.Response:
    """
    Fetch an HTTP/HTTPS URL safely with SSRF, DNS-rebinding, and redirect validation.

    Each hop resolves DNS once, validates all returned IPs, pins the outbound socket
    to a validated public IP with preserved Host/SNI/cert verification, and validates
    any redirect Location before following it up to max_redirects.
    """
    request_headers = dict(headers or {})
    current_url = url
    redirects_followed = 0

    while True:
        target = validate_and_resolve_url(current_url)
        response = _perform_pinned_get(target, request_headers, timeout)

        location = response.headers.get("Location") if response.headers else None
        if response.status_code in REDIRECT_STATUS_CODES and location:
            if redirects_followed >= max_redirects:
                raise requests.TooManyRedirects(
                    f"Exceeded maximum redirects ({max_redirects})"
                )
            redirects_followed += 1
            current_url = urljoin(current_url, location)
            continue

        return response
