"""Tests for :mod:`pyopenhwmon.client`."""

import asyncio

import aiohttp
import aiohttp.web
import pytest
import yarl
from pyopenhwmon import (
    OHMClient,
    OHMConnectionError,
    OHMDataError,
    OHMHTTPError,
    OHMNotFoundError,
    OHMRateLimitError,
    OHMServerError,
    OHMTimeoutError,
    ProbeStatus,
)

from tests.conftest import Factory, Handler, get_free_port


def _json_handler_factory(payload: str) -> Handler:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(text=payload, content_type="application/json")

    return handler


async def test_get_data_valid(client_factory: Factory, valid_payload: str) -> None:
    client = await client_factory(_json_handler_factory(valid_payload))
    ohm = OHMClient(client.host, client.port)
    data = await ohm.get_data()
    assert data.root_name == "Sensor"
    assert len(data.sensors) == 7
    await ohm.close()


async def test_get_data_404(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=404)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    with pytest.raises(OHMNotFoundError) as exc_info:
        await ohm.get_data()
    assert exc_info.value.status == 404
    assert exc_info.value.transient is False
    await ohm.close()


async def test_get_data_429_with_retry_after(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=429, headers={"Retry-After": "1.5"})

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    with pytest.raises(OHMRateLimitError) as exc_info:
        await ohm.get_data()
    assert exc_info.value.retry_after == 1.5
    assert exc_info.value.transient is True
    await ohm.close()


async def test_get_data_429_without_retry_after(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=429)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    with pytest.raises(OHMRateLimitError) as exc_info:
        await ohm.get_data()
    assert exc_info.value.retry_after is None
    await ohm.close()


async def test_get_data_429_invalid_retry_after(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=429, headers={"Retry-After": "abc"})

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    with pytest.raises(OHMRateLimitError) as exc_info:
        await ohm.get_data()
    assert exc_info.value.retry_after is None
    await ohm.close()


async def test_get_data_429_http_date_retry_after(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(
            status=429,
            headers={"Retry-After": "Wed, 01 Jan 2030 00:00:00 GMT"},
        )

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    with pytest.raises(OHMRateLimitError) as exc_info:
        await ohm.get_data()
    assert exc_info.value.retry_after is not None
    assert exc_info.value.retry_after > 0
    await ohm.close()


async def test_get_data_429_past_http_date_retry_after(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(
            status=429,
            headers={"Retry-After": "Wed, 01 Jan 2020 00:00:00 GMT"},
        )

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    with pytest.raises(OHMRateLimitError) as exc_info:
        await ohm.get_data()
    assert exc_info.value.retry_after == 0.0
    await ohm.close()


async def test_get_data_500(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=500)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    with pytest.raises(OHMServerError) as exc_info:
        await ohm.get_data()
    assert exc_info.value.status == 500
    assert exc_info.value.transient is True
    await ohm.close()


async def test_get_data_503(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=503)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    with pytest.raises(OHMServerError) as exc_info:
        await ohm.get_data()
    assert exc_info.value.status == 503
    assert exc_info.value.transient is True
    await ohm.close()


async def test_get_data_400(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=400)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    with pytest.raises(OHMHTTPError) as exc_info:
        await ohm.get_data()
    assert exc_info.value.status == 400
    assert exc_info.value.transient is False
    await ohm.close()


async def test_get_data_204(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=204)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    with pytest.raises(OHMHTTPError) as exc_info:
        await ohm.get_data()
    assert exc_info.value.status == 204
    assert exc_info.value.transient is False
    await ohm.close()


async def test_get_data_invalid_json(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(text="not json", content_type="application/json")

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    with pytest.raises(OHMDataError):
        await ohm.get_data()
    await ohm.close()


async def test_get_data_malformed_root(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(text="null", content_type="application/json")

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    with pytest.raises(OHMDataError):
        await ohm.get_data()
    await ohm.close()


async def test_get_data_connection_error() -> None:
    port = get_free_port()
    ohm = OHMClient("127.0.0.1", port, timeout=1.0)
    with pytest.raises(OHMConnectionError) as exc_info:
        await ohm.get_data()
    assert exc_info.value.transient is True
    await ohm.close()


async def test_get_data_timeout(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        await asyncio.sleep(5)
        return aiohttp.web.Response(text="{}")

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port, timeout=0.1)
    with pytest.raises(OHMTimeoutError) as exc_info:
        await ohm.get_data()
    assert exc_info.value.transient is True
    await ohm.close()


async def test_ping_200(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=200)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    assert await ohm.ping() is True
    await ohm.close()


async def test_ping_404(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=404)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    assert await ohm.ping() is False
    await ohm.close()


async def test_ping_500(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=500)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    assert await ohm.ping() is False
    await ohm.close()


async def test_ping_connection_error() -> None:
    port = get_free_port()
    ohm = OHMClient("127.0.0.1", port, timeout=1.0)
    assert await ohm.ping() is False
    await ohm.close()


async def test_ping_timeout(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        await asyncio.sleep(5)
        return aiohttp.web.Response(status=200)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port, timeout=0.1)
    assert await ohm.ping() is False
    await ohm.close()


async def test_probe_200(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=200)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    result = await ohm.probe()
    assert result.status is ProbeStatus.OK
    assert result.http_status == 200
    await ohm.close()


async def test_probe_404(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=404)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    result = await ohm.probe()
    assert result.status is ProbeStatus.API_DISABLED
    assert result.http_status == 404
    await ohm.close()


async def test_probe_500(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        return aiohttp.web.Response(status=500)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port)
    result = await ohm.probe()
    assert result.status is ProbeStatus.HTTP_ERROR
    assert result.http_status == 500
    await ohm.close()


async def test_probe_connection_error() -> None:
    port = get_free_port()
    ohm = OHMClient("127.0.0.1", port, timeout=1.0)
    result = await ohm.probe()
    assert result.status is ProbeStatus.UNREACHABLE
    assert result.http_status is None
    await ohm.close()


async def test_probe_timeout(client_factory: Factory) -> None:
    async def handler(request: aiohttp.web.Request) -> aiohttp.web.Response:
        await asyncio.sleep(5)
        return aiohttp.web.Response(status=200)

    client = await client_factory(handler)
    ohm = OHMClient(client.host, client.port, timeout=0.1)
    result = await ohm.probe()
    assert result.status is ProbeStatus.UNREACHABLE
    assert result.http_status is None
    await ohm.close()


async def test_get_data_with_external_session(
    client_factory: Factory,
    valid_payload: str,
) -> None:
    client = await client_factory(_json_handler_factory(valid_payload))
    async with aiohttp.ClientSession() as session:
        ohm = OHMClient(client.host, client.port, session=session)
        data = await ohm.get_data()
        assert len(data.sensors) == 7
        # The caller-provided session is never closed by the client.
        assert session.closed is False
        await ohm.close()
        assert session.closed is False


async def test_get_session_creates_and_reuses(
    client_factory: Factory,
    valid_payload: str,
) -> None:
    client = await client_factory(_json_handler_factory(valid_payload))
    ohm = OHMClient(client.host, client.port)
    await ohm.get_data()
    first = ohm._own_session
    assert first is not None
    await ohm.get_data()
    assert ohm._own_session is first
    await ohm.close()


async def test_get_session_recreates_after_external_close(
    client_factory: Factory,
    valid_payload: str,
) -> None:
    client = await client_factory(_json_handler_factory(valid_payload))
    ohm = OHMClient(client.host, client.port)
    await ohm.get_data()
    first = ohm._own_session
    assert first is not None
    await first.close()
    await ohm.get_data()
    assert ohm._own_session is not None
    assert ohm._own_session is not first
    await ohm.close()


async def test_close_own_session(
    client_factory: Factory,
    valid_payload: str,
) -> None:
    client = await client_factory(_json_handler_factory(valid_payload))
    ohm = OHMClient(client.host, client.port)
    await ohm.get_data()
    assert ohm._own_session is not None
    await ohm.close()
    assert ohm._own_session is None


async def test_close_no_session() -> None:
    ohm = OHMClient("127.0.0.1", 1)
    await ohm.close()
    assert ohm._own_session is None


async def test_context_manager(
    client_factory: Factory,
    valid_payload: str,
) -> None:
    client = await client_factory(_json_handler_factory(valid_payload))
    async with OHMClient(client.host, client.port) as ohm:
        data = await ohm.get_data()
        assert len(data.sensors) == 7
    assert ohm._own_session is None


def test_url_ipv4() -> None:
    ohm = OHMClient("192.168.1.50")
    assert isinstance(ohm.url, yarl.URL)
    assert str(ohm.url) == "http://192.168.1.50:8085/data.json"


def test_url_ipv6() -> None:
    ohm = OHMClient("::1")
    assert str(ohm.url) == "http://[::1]:8085/data.json"


def test_url_https() -> None:
    ohm = OHMClient("example.com", scheme="https")
    assert str(ohm.url) == "https://example.com:8085/data.json"


def test_url_custom_port() -> None:
    ohm = OHMClient("192.168.1.50", 9000)
    assert str(ohm.url) == "http://192.168.1.50:9000/data.json"


def test_invalid_scheme() -> None:
    for bad in ("ftp", "htp"):
        with pytest.raises(ValueError, match="Unsupported scheme"):
            OHMClient("192.168.1.50", scheme=bad)


def test_scheme_case_insensitive() -> None:
    ohm = OHMClient("example.com", scheme="HTTPS")
    assert str(ohm.url) == "https://example.com:8085/data.json"


def test_invalid_host() -> None:
    with pytest.raises(ValueError, match="host must be a non-empty string"):
        OHMClient("")


def test_invalid_port_zero() -> None:
    with pytest.raises(ValueError, match="port must be in 1-65535"):
        OHMClient("192.168.1.50", 0)


def test_invalid_port_too_high() -> None:
    with pytest.raises(ValueError, match="port must be in 1-65535"):
        OHMClient("192.168.1.50", 70000)


def test_invalid_port_negative() -> None:
    with pytest.raises(ValueError, match="port must be in 1-65535"):
        OHMClient("192.168.1.50", -1)


def test_invalid_timeout_zero() -> None:
    with pytest.raises(ValueError, match="timeout must be positive"):
        OHMClient("192.168.1.50", timeout=0)


def test_invalid_connect_timeout() -> None:
    with pytest.raises(ValueError, match="connect_timeout must be positive"):
        OHMClient("192.168.1.50", connect_timeout=0)


def test_invalid_read_timeout() -> None:
    with pytest.raises(ValueError, match="read_timeout must be positive"):
        OHMClient("192.168.1.50", read_timeout=-1)


def test_valid_custom_timeouts() -> None:
    ohm = OHMClient(
        "192.168.1.50",
        timeout=5.0,
        connect_timeout=2.0,
        read_timeout=3.0,
    )
    assert ohm._timeout == 5.0
    assert ohm._connect_timeout == 2.0
    assert ohm._read_timeout == 3.0
