"""Tests for :mod:`pyopenhwmon.exceptions`."""

import pytest
from pyopenhwmon import (
    OHMConnectionError,
    OHMDataError,
    OHMError,
    OHMHTTPError,
    OHMNotFoundError,
    OHMRateLimitError,
    OHMServerError,
    OHMTimeoutError,
)


def test_ohm_error_is_exception() -> None:
    assert issubclass(OHMError, Exception)


def test_transient_flags() -> None:
    assert OHMError.transient is False
    assert OHMConnectionError.transient is True
    assert OHMTimeoutError.transient is True
    assert OHMHTTPError.transient is False
    assert OHMNotFoundError.transient is False
    assert OHMRateLimitError.transient is True
    assert OHMServerError.transient is True
    assert OHMDataError.transient is True


def test_hierarchy() -> None:
    assert issubclass(OHMConnectionError, OHMError)
    assert issubclass(OHMTimeoutError, OHMError)
    assert issubclass(OHMHTTPError, OHMError)
    assert issubclass(OHMNotFoundError, OHMHTTPError)
    assert issubclass(OHMRateLimitError, OHMHTTPError)
    assert issubclass(OHMServerError, OHMHTTPError)
    assert issubclass(OHMDataError, OHMError)


def test_http_error_attributes() -> None:
    err = OHMHTTPError(500, "http://x/data.json")
    assert err.status == 500
    assert err.url == "http://x/data.json"
    assert "500" in str(err)


def test_not_found_error() -> None:
    err = OHMNotFoundError(404, "http://x/data.json")
    assert err.status == 404
    assert err.transient is False


def test_rate_limit_error_retry_after() -> None:
    err = OHMRateLimitError(429, "http://x/data.json", retry_after=2.5)
    assert err.retry_after == 2.5
    assert err.transient is True


def test_rate_limit_error_default_retry_after() -> None:
    err = OHMRateLimitError(429, "http://x/data.json")
    assert err.retry_after is None


def test_server_error() -> None:
    err = OHMServerError(503, "http://x/data.json")
    assert err.status == 503
    assert err.url == "http://x/data.json"
    assert err.transient is True
    assert "503" in str(err)


def test_exception_messages() -> None:
    assert str(OHMError("boom")) == "boom"
    assert "HTTP 404" in str(OHMNotFoundError(404, "http://x"))
    assert "HTTP 429" in str(OHMRateLimitError(429, "http://x"))
    assert "HTTP 500" in str(OHMHTTPError(500, "http://x"))


def test_exceptions_are_caught_as_base() -> None:
    with pytest.raises(OHMError):
        raise OHMDataError("bad")
