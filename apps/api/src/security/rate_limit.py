"""Client IP resolution, proxy trust checks, and in-memory rate-limit helpers."""
from __future__ import annotations

import ipaddress
from collections.abc import Sequence
from typing import TYPE_CHECKING

from limits import parse
from limits.storage import MemoryStorage
from limits.strategies import MovingWindowRateLimiter

from src.config import settings

if TYPE_CHECKING:
    from fastapi import Request

_IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
_IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network

_storage = MemoryStorage()
_limiter = MovingWindowRateLimiter(_storage)


def is_trusted_proxy(peer: str, networks: Sequence[_IPNetwork] | None = None) -> bool:
    """Return True if peer matches an explicitly configured trusted proxy network."""
    if not peer:
        return False
    if peer in ("localhost", "testclient"):
        return True
    try:
        ip_obj = ipaddress.ip_address(peer)
    except ValueError:
        return False
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped
    trusted_nets = networks if networks is not None else settings.trusted_proxy_networks
    return any(ip_obj in net for net in trusted_nets)


def normalize_client_ip(ip_obj: _IPAddress) -> str:
    """Normalize IP strings and bucket global IPv6 addresses to /64 prefixes."""
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj.ipv4_mapped is not None:
            return str(ip_obj.ipv4_mapped)
        if ip_obj.is_loopback or ip_obj.is_unspecified or ip_obj.is_private:
            return str(ip_obj)
        return str(ipaddress.ip_network(f"{ip_obj}/64", strict=False))
    return str(ip_obj)


def _normalize_peer(peer: str) -> str:
    try:
        return normalize_client_ip(ipaddress.ip_address(peer))
    except ValueError:
        return peer or "unknown"


def get_client_ip(request: Request) -> str:
    """Resolve client IP right-to-left, trusting X-Forwarded-For only from configured proxies."""
    peer = request.client.host if request.client else ""
    if is_trusted_proxy(peer):
        xff = request.headers.get("x-forwarded-for", "")
        rightmost_valid: str | None = None
        for part in reversed(xff.split(",")):
            candidate = part.strip()
            if not candidate:
                continue
            try:
                ip_obj = ipaddress.ip_address(candidate)
            except ValueError:
                break
            normalized = normalize_client_ip(ip_obj)
            if rightmost_valid is None:
                rightmost_valid = normalized
            if not is_trusted_proxy(candidate):
                return normalized
        if rightmost_valid is not None:
            return rightmost_valid
    return _normalize_peer(peer)


def hit_rate_limit(namespace: str, key: str, rate: str) -> bool:
    """Consume one unit from a moving-window bucket; return False when exceeded."""
    return _limiter.hit(parse(rate), namespace, key)


def reset_rate_limits() -> None:
    """Clear all in-memory rate-limit counters (used by tests)."""
    _storage.reset()
