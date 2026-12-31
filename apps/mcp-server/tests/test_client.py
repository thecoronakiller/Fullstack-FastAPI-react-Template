import pytest

from src.tools._client import _headers, set_request_token


def test_headers_requires_per_request_bearer_token():
    set_request_token(None)
    with pytest.raises(PermissionError):
        _headers()
    assert _headers(require_auth=False) == {}


def test_headers_forwards_bearer_token():
    set_request_token("jwt-token-value")
    try:
        assert _headers() == {"Authorization": "Bearer jwt-token-value"}
    finally:
        set_request_token(None)
