import ipaddress
import socket
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.dependencies import _get_client_ip
from src.security.middleware import MaxBodySizeMiddleware, McpRateLimitMiddleware
from src.security.rate_limit import normalize_client_ip
from src.security.url_validator import validate_outbound_url


def _make_request(peer: str, xff: str = ""):
    headers = {"x-forwarded-for": xff} if xff else {}
    return SimpleNamespace(client=SimpleNamespace(host=peer), headers=headers)


def test_client_ip_ignores_spoofed_leftmost_xff():
    req = _make_request("127.0.0.1", "1.2.3.4, 203.0.113.55")
    assert _get_client_ip(req) == "203.0.113.55"


def test_client_ip_skips_chained_trusted_proxies_right_to_left():
    req = _make_request("172.18.0.5", "9.9.9.9, 198.51.100.42, 172.18.0.2")
    assert _get_client_ip(req) == "198.51.100.42"


@pytest.mark.parametrize("untrusted_peer", ["203.0.113.99", "192.168.1.50", "10.0.0.2"])
def test_client_ip_ignores_xff_from_untrusted_peer(untrusted_peer: str):
    req = _make_request(untrusted_peer, "1.2.3.4")
    assert _get_client_ip(req) == untrusted_peer


def test_ipv6_client_ip_normalized_and_bucketed_to_64():
    a = normalize_client_ip(ipaddress.ip_address("2606:2800:0220:0001::0001"))
    b = normalize_client_ip(ipaddress.ip_address("2606:2800:220:1::abcd"))
    assert a == "2606:2800:220:1::/64"
    assert a == b
    assert normalize_client_ip(ipaddress.ip_address("::1")) == "::1"
    assert normalize_client_ip(ipaddress.ip_address("::ffff:198.51.100.7")) == "198.51.100.7"


@pytest.mark.parametrize(
    "blocked_url",
    [
        "https://100.64.0.1:8000",
        "https://100.100.100.100/latest",
        "https://127.0.0.1:8000",
        "https://[::ffff:127.0.0.1]:8000",
        "https://[2002:7f00:0001::]:8000",
        "https://169.254.169.254/latest/meta-data/",
        "https://localhost:5432",
        "https://db:5432",
        "https://worker:8000",
        "https://2130706433/",
        "https://0x7f000001/",
        "https://127.1/",
        "https://0177.0.0.1/",
        "https://127.0.0.1\\foo.example.com",
        "https://user:pass@example.com",
        "http://93.184.216.34/data",
        "ftp://example.com/file",
        "",
    ],
)
def test_ssrf_validator_blocks_internal_obfuscated_and_http_targets(blocked_url: str):
    with pytest.raises(ValueError):
        validate_outbound_url(blocked_url, resolve_dns=False)


def test_ssrf_validator_allows_https_and_opt_in_http_and_fails_closed_on_dns_issues():
    assert validate_outbound_url("https://93.184.216.34/data") == "https://93.184.216.34/data"
    assert validate_outbound_url("http://93.184.216.34/data", allow_http=True) == "http://93.184.216.34/data"
    with pytest.raises(ValueError, match="Could not resolve"):
        validate_outbound_url("https://nonexistent.invalid.example.test", resolve_dns=True)
    with patch("src.security.url_validator.socket.getaddrinfo", return_value=[]):
        with pytest.raises(ValueError, match="Could not resolve"):
            validate_outbound_url("https://empty.example.com", resolve_dns=True)
    bad_addr = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("not-an-ip", 443))]
    with patch("src.security.url_validator.socket.getaddrinfo", return_value=bad_addr):
        with pytest.raises(ValueError, match="invalid IP"):
            validate_outbound_url("https://broken.example.com", resolve_dns=True)


def test_max_body_size_middleware_rejects_oversized_and_invalid_lengths():
    mini_app = FastAPI()
    mini_app.add_middleware(MaxBodySizeMiddleware, max_bytes=16)

    from fastapi import Request

    @mini_app.post("/echo")
    async def echo(request: Request):
        await request.body()
        return {"ok": True}

    with TestClient(mini_app) as test_client:
        assert test_client.post("/echo", content=b"short").status_code == 200
        assert test_client.post("/echo", content=b"x" * 17).status_code == 413
        assert (
            test_client.post("/echo", content=b"ok", headers={"Content-Length": "abc"}).status_code == 400
        )
        assert (
            test_client.post("/echo", content=b"ok", headers={"Content-Length": "-5"}).status_code == 400
        )

        # Simulate chunked request without Content-Length header exceeding limit
        def _stream_body():
            yield b"a" * 10
            yield b"b" * 10

        assert test_client.post("/echo", content=_stream_body()).status_code == 413


def test_mcp_rate_limit_middleware_enforces_limit():
    mini_app = FastAPI()
    mini_app.add_middleware(McpRateLimitMiddleware, rate_limit="2/minute")

    @mini_app.post("/mcp")
    async def mcp_dummy():
        return {"ok": True}

    with TestClient(mini_app) as test_client:
        assert test_client.post("/mcp").status_code == 200
        assert test_client.post("/mcp").status_code == 200
        limited = test_client.post("/mcp")
        assert limited.status_code == 429
        assert limited.headers["Retry-After"] == "60"
