"""Immutable data models for OHM data.

The models mirror the shape of the OHM ``/data.json`` payload without
interpreting it: numeric fields are parsed to ``float | None`` while the raw
strings are preserved for diagnostics.
"""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Sensor:
    """A single OHM sensor reading.

    Attributes:
        name: The sensor's display name (the node's ``Text``).
        value: The parsed numeric value, or ``None`` if unavailable.
        min: The parsed minimum, or ``None``.
        max: The parsed maximum, or ``None``.
        unit: The unit string (e.g. ``"°C"``), or ``None``.
        raw_value: The raw ``Value`` string as sent by OHM.
        computer: The name of the computer this sensor belongs to.
        path: The index path from the root node (for diagnostics).
        unique_id: A stable, human-readable identifier built from the name
            path (computer/type/category/sensor).
    """

    name: str
    value: float | None
    min: float | None
    max: float | None
    unit: str | None
    raw_value: str | None
    computer: str
    path: tuple[int, ...]
    unique_id: str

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
