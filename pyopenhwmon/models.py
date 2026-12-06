"""Immutable data models for OHM data.

The models mirror the shape of the OHM ``/data.json`` payload without
interpreting it: numeric fields are parsed to ``float | None`` while the raw
strings are preserved for diagnostics.
"""

from dataclasses import asdict, dataclass
from enum import Enum


@dataclass(frozen=True)
class Sensor:
    """A single OHM sensor reading.

    Attributes:
        name: The sensor's display name (the node's ``Text``).
        value: The parsed numeric value, or ``None`` if unavailable.
        min_value: The parsed minimum, or ``None``.
        max_value: The parsed maximum, or ``None``.
        unit: The unit string (e.g. ``"°C"``), or ``None``.
        raw_value: The raw ``Value`` string as sent by OHM.
        computer: The name of the computer this sensor belongs to.
        path: The index path from the root node (for diagnostics).
        unique_id: A stable, human-readable identifier built from the name
            path (computer/type/category/sensor). Note: two computers that
            share the same name produce colliding ``unique_id`` values (a
            rare edge case, matching the legacy integration).
        name_path: The name path from the computer node to this sensor
            (inclusive of both ends). ``unique_id`` is
            ``"/".join(name_path)``. Use this instead of splitting
            ``unique_id`` when a node name may contain ``/``.
    """

    name: str
    value: float | None
    min_value: float | None
    max_value: float | None
    unit: str | None
    raw_value: str | None
    computer: str
    path: tuple[int, ...]
    unique_id: str
    name_path: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        """Return a plain-dict representation (for diagnostics/logging)."""
        return asdict(self)


@dataclass(frozen=True)
class Computer:
    """A computer (hardware) node and the sensors beneath it."""

    name: str
    sensors: tuple[Sensor, ...]

    def to_dict(self) -> dict[str, object]:
        """Return a plain-dict representation (for diagnostics/logging)."""
        return asdict(self)


@dataclass(frozen=True)
class OHMData:
    """A full snapshot of the OHM data tree."""

    root_name: str
    computers: tuple[Computer, ...]
    sensors: tuple[Sensor, ...]

    def to_dict(self) -> dict[str, object]:
        """Return a plain-dict representation (for diagnostics/logging)."""
        return asdict(self)


class ProbeStatus(Enum):
    """Outcome of a connectivity probe."""

    OK = "ok"  # HTTP 200 — API reachable and enabled
    API_DISABLED = "api_disabled"  # HTTP 404 — host up, but /data.json absent
    HTTP_ERROR = "http_error"  # other 4xx/5xx
    UNREACHABLE = "unreachable"  # connection error or timeout


@dataclass(frozen=True)
class ProbeResult:
    """Result of :meth:`OHMClient.probe`."""

    status: ProbeStatus
    http_status: int | None = None  # HTTP status when a response was received
