from types import SimpleNamespace

import pytest

from src.dependencies import _get_client_ip
from src.security.url_validator import validate_outbound_url


def _make_request(peer: str, xff: str = ""):
    headers = {"x-forwarded-for": xff} if xff else {}
    return SimpleNamespace(client=SimpleNamespace(host=peer), headers=headers)


def test_client_ip_ignores_spoofed_leftmost_xff():
    req = _make_request("127.0.0.1", "1.2.3.4, 203.0.113.55")
    assert _get_client_ip(req) == "203.0.113.55"


def test_client_ip_skips_chained_private_proxies_right_to_left():
    req = _make_request("172.18.0.5", "9.9.9.9, 198.51.100.42, 10.0.0.2")
    assert _get_client_ip(req) == "198.51.100.42"


def test_client_ip_ignores_xff_from_untrusted_peer():
    req = _make_request("203.0.113.99", "1.2.3.4")
    assert _get_client_ip(req) == "203.0.113.99"


@pytest.mark.parametrize(
    "blocked_url",
    [
        "http://100.64.0.1:8000",
        "http://100.100.100.100/latest",
        "http://127.0.0.1:8000",
        "http://[::ffff:127.0.0.1]:8000",
        "http://[2002:7f00:0001::]:8000",
        "http://169.254.169.254/latest/meta-data/",
        "http://localhost:5432",
        "http://db:5432",
        "http://user:pass@example.com",
        "ftp://example.com/file",
        "",
    ],
)
def test_ssrf_validator_blocks_internal_and_tailscale_targets(blocked_url: str):
    with pytest.raises(ValueError):
        validate_outbound_url(blocked_url, resolve_dns=False)


def test_ssrf_validator_allows_public_ip_and_fails_closed_on_dns_error():
    assert validate_outbound_url("https://93.184.216.34/data") == "https://93.184.216.34/data"
    with pytest.raises(ValueError, match="Could not resolve"):
        validate_outbound_url("https://nonexistent.invalid.example.test", resolve_dns=True)
