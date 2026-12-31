"""Outbound URL validation helpers to prevent SSRF.

Note on DNS rebinding (TOCTOU): this helper validates the resolved IP(s) at
check time. For high-security outbound fetches, pin the resolved IP on the
actual HTTP transport and disable redirects on the client.
"""
from __future__ import annotations

import ipaddress
import re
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

_IPV4_PART_RE = re.compile(r"^(?:0x[0-9a-f]+|0[0-7]*|[1-9][0-9]*)$")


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


def _is_obfuscated_ip(host: str) -> bool:
    """Detect decimal, hex, octal, or shorthand IPv4 representations (e.g., 2130706433, 0x7f000001, 127.1)."""
    if host.isdigit() or host.startswith("0x"):
        return True
    parts = host.split(".")
    return 2 <= len(parts) <= 4 and all(_IPV4_PART_RE.fullmatch(part) is not None for part in parts)


def _parse_and_check_host(url: str, *, allow_http: bool) -> tuple[str, str]:
    cleaned = (url or "").strip()
    if not cleaned or any(ord(c) < 32 or ord(c) == 127 or c.isspace() for c in cleaned):
        raise ValueError("URL must not be empty")
    if "\\" in cleaned:
        raise ValueError("URL must not contain backslashes")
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
    if "\\" in parsed.netloc:
        raise ValueError("URL must not contain backslashes")

    host = host_raw.rstrip(".").lower()
    if not host:
        raise ValueError("URL must contain a valid hostname")
    if host in _FORBIDDEN_HOSTS or host.endswith((".internal", ".local", ".localhost")):
        raise ValueError("Blocked internal hostname")
    return cleaned, host


def validate_outbound_url(url: str, *, allow_http: bool = False, resolve_dns: bool = True) -> str:
    """Validate an outbound URL against SSRF vectors (internal hosts, private/Tailscale IPs, obfuscated IPs)."""
    cleaned, host = _parse_and_check_host(url, allow_http=allow_http)

    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        ip_obj = None

    if ip_obj is not None:
        if _is_forbidden_ip(ip_obj):
            raise ValueError("URL points to a blocked internal IP")
        return cleaned

    if _is_obfuscated_ip(host):
        raise ValueError("Blocked non-canonical IP address")
    if "." not in host:
        raise ValueError("Blocked internal hostname")

    if not resolve_dns:
        return cleaned

    try:
        addr_info = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError("Could not resolve hostname") from exc

    if not addr_info:
        raise ValueError("Could not resolve hostname")

    checked = 0
    for _, _, _, _, sockaddr in addr_info:
        addr_str = str(sockaddr[0]).split("%", 1)[0]
        try:
            resolved_ip = ipaddress.ip_address(addr_str)
        except ValueError as exc:
            raise ValueError("Resolved to invalid IP address") from exc
        if _is_forbidden_ip(resolved_ip):
            raise ValueError("URL resolves to a blocked internal IP")
        checked += 1

    if checked == 0:
        raise ValueError("Could not resolve hostname")

    return cleaned
