"""Outbound URL validation helpers to prevent SSRF.

Note on DNS rebinding (TOCTOU): this helper validates the resolved IP(s) at
check time. For high-security outbound fetches, pin the resolved IP on the
actual HTTP transport or disable redirects on the client.
"""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit

_FORBIDDEN_HOSTS = frozenset({
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "metadata.google.internal",
    "metadata",
    "api",
    "db",
    "web",
    "redis",
    "postgres",
})

# RFC 6598 Shared Address Space (CGNAT / Tailscale 100.64.0.0/10) is not marked
# is_private in Python's ipaddress module and must be blocked explicitly.
_EXTRA_FORBIDDEN_NETS = (
    ipaddress.ip_network("100.64.0.0/10"),
)


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True if an IP address is non-global (private, loopback, link-local, CGNAT/Tailscale, etc.)."""
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj.ipv4_mapped is not None and _is_forbidden_ip(ip_obj.ipv4_mapped):
            return True
        if ip_obj.sixtofour is not None and _is_forbidden_ip(ip_obj.sixtofour):
            return True
        if ip_obj.teredo is not None:
            server_ip, client_ip = ip_obj.teredo
            if _is_forbidden_ip(server_ip) or _is_forbidden_ip(client_ip):
                return True
    if any(ip_obj in net for net in _EXTRA_FORBIDDEN_NETS):
        return True
    return (
        not ip_obj.is_global
        or ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_outbound_url(url: str, *, allow_http: bool = True, resolve_dns: bool = True) -> str:
    """Validate an outbound URL against SSRF vectors (internal hosts, private/Tailscale IPs, credentials)."""
    cleaned = (url or "").strip()
    if not cleaned or any(ord(c) < 32 for c in cleaned):
        raise ValueError("URL must not be empty")
    try:
        parsed = urlsplit(cleaned)
        host_raw = parsed.hostname or ""
    except ValueError as exc:
        raise ValueError("Invalid URL") from exc

    allowed_schemes = {"http", "https"} if allow_http else {"https"}
    if parsed.scheme.lower() not in allowed_schemes:
        raise ValueError(f"Unsupported URL scheme '{parsed.scheme}'")
    if parsed.username or parsed.password:
        raise ValueError("URL must not contain embedded credentials")

    host = host_raw.rstrip(".").lower()
    if not host:
        raise ValueError("URL must contain a valid hostname")
    if host in _FORBIDDEN_HOSTS or host.endswith((".internal", ".local", ".localhost")):
        raise ValueError("Blocked internal hostname")

    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        ip_obj = None

    if ip_obj is not None:
        if _is_forbidden_ip(ip_obj):
            raise ValueError("URL points to a blocked internal IP")
        return cleaned

    if not resolve_dns:
        return cleaned

    try:
        addr_info = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError("Could not resolve hostname") from exc

    for _, _, _, _, sockaddr in addr_info:
        addr_str = str(sockaddr[0]).split("%", 1)[0]
        try:
            resolved_ip = ipaddress.ip_address(addr_str)
        except ValueError:
            continue
        if _is_forbidden_ip(resolved_ip):
            raise ValueError("URL resolves to a blocked internal IP")

    return cleaned
