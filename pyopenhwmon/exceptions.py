"""Exception hierarchy for the pyopenhwmon client.

Every exception derives from :class:`OHMError`, which exposes a ``transient``
flag so callers (for example a Home Assistant ``DataUpdateCoordinator``) can
decide whether a failure is worth retrying without string-matching messages.
"""


class OHMError(Exception):
    """Base class for all pyopenhwmon errors.

    Attributes:
        transient: ``True`` when the failure is likely to clear up if the
            request is retried (network problems, timeouts, rate limiting).
    """

    transient: bool = False


class OHMConnectionError(OHMError):
    """A connection-level failure (DNS error, refused, reset)."""

    transient = True


class OHMTimeoutError(OHMError):
    """A connect or read timeout."""

    transient = True


class OHMHTTPError(OHMError):
    """An unexpected HTTP status code (4xx/5xx)."""

    def __init__(self, status: int, url: str) -> None:
        """Initialize with the HTTP status and request URL."""
        self.status = status
        self.url = url
        super().__init__(f"HTTP {status} from {url}")


class OHMNotFoundError(OHMHTTPError):
    """HTTP 404 — the OHM API is disabled or the host/port is wrong."""

    transient = False


class OHMRateLimitError(OHMHTTPError):
    """HTTP 429 — the server is rate limiting the client."""

    transient = True

    def __init__(
        self,
        status: int,
        url: str,
        *,
        retry_after: float | None = None,
    ) -> None:
        """Initialize with the status, URL, and optional retry-after seconds."""
        super().__init__(status, url)
        self.retry_after = retry_after


class OHMServerError(OHMHTTPError):
    """HTTP 5xx — a server-side failure (likely transient)."""

    transient = True


class OHMDataError(OHMError):
    """The payload was malformed or had an unexpected shape.

    Treated as transient: a malformed or truncated payload (for example
    while the server is mid-restart) may succeed on retry, so consumers
    should retain their last good data and retry.
    """

    transient = True
