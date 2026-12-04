"""pyopenhwmon — async client for the Open Hardware Monitor remote server.

This package provides a modern, fully-typed, async client for the Open
Hardware Monitor (OHM) ``/data.json`` API. It is intended for use both as a
standalone library and as the data layer for the Home Assistant Open
Hardware Monitor integration.
"""

from .client import OHMClient
from .exceptions import (
    OHMConnectionError,
    OHMDataError,
    OHMError,
    OHMHTTPError,
    OHMNotFoundError,
    OHMRateLimitError,
    OHMServerError,
    OHMTimeoutError,
)
from .models import Computer, OHMData, ProbeResult, ProbeStatus, Sensor

__all__ = [
    "Computer",
    "OHMClient",
    "OHMConnectionError",
    "OHMData",
    "OHMDataError",
    "OHMError",
    "OHMHTTPError",
    "OHMNotFoundError",
    "OHMRateLimitError",
    "OHMServerError",
    "OHMTimeoutError",
    "ProbeResult",
    "ProbeStatus",
    "Sensor",
]

__version__ = "0.2.0"
