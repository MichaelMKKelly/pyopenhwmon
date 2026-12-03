"""Async client for the Open Hardware Monitor (OHM) remote server."""

import logging
from types import TracebackType
from typing import Final, Self

import aiohttp
import yarl

from .exceptions import (
    OHMConnectionError,
    OHMDataError,
    OHMHTTPError,
    OHMNotFoundError,
    OHMRateLimitError,
    OHMTimeoutError,
)
from .models import OHMData
from .parsing import parse_data

_LOGGER: Final = logging.getLogger(__name__)

DEFAULT_PORT: Final = 8085
DATA_PATH: Final = "/data.json"


class OHMClient:
    """Async client for the OHM remote server.

    Args:
        host: The OHM server host (IPv4/IPv6 literal or hostname).
        port: The OHM server port (default ``8085``).
        session: An optional caller-provided ``aiohttp.ClientSession``. If
            given, it is used as-is and never closed by this client.
        scheme: ``"http"`` (default) or ``"https"``.
        timeout: Total request timeout in seconds (default ``10.0``).
    """

    def __init__(
        self,
        host: str,
        port: int = DEFAULT_PORT,
        *,
        session: aiohttp.ClientSession | None = None,
        scheme: str = "http",
        timeout: float = 10.0,
    ) -> None:
        """Initialize the client (no I/O happens until a request is made)."""
        self._host = host
        self._port = port
        self._scheme = scheme
        self._timeout = timeout
        self._external_session = session
        self._own_session: aiohttp.ClientSession | None = None
        self._url = self._build_url()

    def _build_url(self) -> yarl.URL:
        """Build the ``/data.json`` URL (IPv6-safe via ``yarl``)."""
        return yarl.URL.build(
            scheme=self._scheme,
            host=self._host,
            port=self._port,
            path=DATA_PATH,
        )

    @property
    def url(self) -> yarl.URL:
        """The absolute URL of the OHM data endpoint."""
        return self._url

    def _get_session(self) -> aiohttp.ClientSession:
        """Return the session to use, creating our own if needed."""
        if self._external_session is not None:
            return self._external_session
        if self._own_session is None or self._own_session.closed:
            self._own_session = aiohttp.ClientSession()
        return self._own_session

    async def get_data(self) -> OHMData:
        """Fetch and parse the OHM data tree.

        Raises:
            OHMTimeoutError: On a connect/read timeout.
            OHMConnectionError: On a connection-level failure.
            OHMNotFoundError: On HTTP 404.
            OHMRateLimitError: On HTTP 429.
            OHMHTTPError: On any other 4xx/5xx status.
            OHMDataError: On a malformed payload.
        """
        _LOGGER.debug("Fetching OHM data from %s", self._url)
        session = self._get_session()
        try:
            async with session.get(
                self._url,
                timeout=aiohttp.ClientTimeout(total=self._timeout),
            ) as resp:
                return await self._handle_response(resp)
        except TimeoutError as err:
            raise OHMTimeoutError(f"Timed out connecting to {self._url}") from err
        except aiohttp.ClientError as err:
            raise OHMConnectionError(f"Connection error to {self._url}: {err}") from err

    async def _handle_response(self, resp: aiohttp.ClientResponse) -> OHMData:
        """Map an HTTP response to an :class:`OHMData` or a specific error."""
        if resp.status == 404:
            raise OHMNotFoundError(404, str(self._url))
        if resp.status == 429:
            retry_after = _parse_retry_after(resp.headers.get("Retry-After"))
            raise OHMRateLimitError(429, str(self._url), retry_after=retry_after)
        if resp.status >= 400:
            raise OHMHTTPError(resp.status, str(self._url))
        try:
            body = await resp.json(content_type=None)
        except (aiohttp.ClientResponseError, ValueError) as err:
            raise OHMDataError(f"Invalid JSON from {self._url}: {err}") from err
        return parse_data(body)

    async def ping(self) -> bool:
        """Lightweight connectivity check.

        Returns:
            ``True`` if the server answered with HTTP 200, else ``False``.
        """
        session = self._get_session()
        try:
            async with session.get(
                self._url,
                timeout=aiohttp.ClientTimeout(total=min(self._timeout, 5.0)),
            ) as resp:
                return resp.status == 200
        except (aiohttp.ClientError, TimeoutError):
            return False

    async def close(self) -> None:
        """Close the session if this client created it."""
        if self._own_session is not None and not self._own_session.closed:
            await self._own_session.close()
            self._own_session = None

    async def __aenter__(self) -> Self:
        """Enter the async context manager."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Exit the async context manager, closing our session if any."""
        await self.close()


def _parse_retry_after(value: str | None) -> float | None:
    """Parse a ``Retry-After`` header value into seconds (or ``None``)."""
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None
