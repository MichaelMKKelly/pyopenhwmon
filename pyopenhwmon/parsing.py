"""Parsing of the raw OHM ``/data.json`` payload into data models.

The parser is deliberately tolerant: a malformed or unexpected node is
skipped rather than allowed to crash an entire update. Only the root node is
treated as a hard contract — if it is not a well-formed object with a ``Text``
name and a ``Children`` list, an :class:`~pyopenhwmon.exceptions.OHMDataError`
is raised.
"""

import logging
from collections.abc import Mapping
from typing import Any, Final

from .exceptions import OHMDataError
from .models import Computer, OHMData, Sensor

_LOGGER: Final = logging.getLogger(__name__)


def parse_data(raw: object) -> OHMData:
    """Parse a raw OHM JSON payload into an :class:`OHMData` snapshot.

    Args:
        raw: The decoded JSON body (typically a ``dict``).

    Returns:
        An :class:`OHMData` snapshot of the tree.

    Raises:
        OHMDataError: If the root node is malformed.
    """
    if not isinstance(raw, dict):
        raise OHMDataError("Payload root must be a JSON object")
    root_name = _require_str(raw, "Text", "root")
    root_children = _require_list(raw, "Children", "root")

    computers: list[Computer] = []
    all_sensors: list[Sensor] = []
    for i, comp_node in enumerate(root_children):
        if not isinstance(comp_node, dict):
            continue
        comp_name = comp_node.get("Text")
        if not isinstance(comp_name, str):
            continue
        comp_sensors: list[Sensor] = []
        comp_children = comp_node.get("Children")
        if not isinstance(comp_children, list):
            comp_children = []
        for j, child in enumerate(comp_children):
            _walk(
                child,
                computer=comp_name,
                name_path=[comp_name],
                index_path=(i, j),
                sensors=comp_sensors,
            )
        computers.append(Computer(name=comp_name, sensors=tuple(comp_sensors)))
        all_sensors.extend(comp_sensors)
    return OHMData(
        root_name=root_name,
        computers=tuple(computers),
        sensors=tuple(all_sensors),
    )


def _walk(
    node: object,
    *,
    computer: str,
    name_path: list[str],
    index_path: tuple[int, ...],
    sensors: list[Sensor],
) -> None:
    """Recursively walk a node, collecting sensor leaves into ``sensors``.

    ``name_path`` is the name path to the node's parent; the node's own
    ``Text`` is appended before descending. A node without a ``Text`` name is
    skipped along with its subtree.
    """
    if not isinstance(node, dict):
        return
    text = node.get("Text")
    if not isinstance(text, str):
        return
    name_path = [*name_path, text]
    children = node.get("Children")
    if not isinstance(children, list) or not children:
        _maybe_add_sensor(node, computer, name_path, index_path, sensors)
        return
    for k, child in enumerate(children):
        _walk(
            child,
            computer=computer,
            name_path=name_path,
            index_path=(*index_path, k),
            sensors=sensors,
        )


def _maybe_add_sensor(
    node: Mapping[str, Any],
    computer: str,
    name_path: list[str],
    index_path: tuple[int, ...],
    sensors: list[Sensor],
) -> None:
    """Add ``node`` as a sensor if it looks like one (leaf with a reading).

    A node is a sensor iff it has no children and its ``Value`` contains a
    space (i.e. looks like ``<number> <unit>``), or is the literal ``"-"``
    (a sensor with no current reading, included with ``value=None``).
    """
    value = node.get("Value")
    if not isinstance(value, str) or (" " not in value and value != "-"):
        _LOGGER.debug(
            "Skipping non-sensor leaf %r (value=%r) at index path %s",
            name_path[-1],
            value,
            index_path,
        )
        return
    value_float, unit = _parse_reading(value)
    min_float, _ = _parse_reading(node.get("Min"))
    max_float, _ = _parse_reading(node.get("Max"))
    sensors.append(
        Sensor(
            name=name_path[-1],
            value=value_float,
            min_value=min_float,
            max_value=max_float,
            unit=unit,
            raw_value=value,
            computer=computer,
            path=index_path,
            unique_id="/".join(name_path),
            name_path=tuple(name_path),
        )
    )


def _parse_reading(value: object) -> tuple[float | None, str | None]:
    """Parse a ``<number> <unit>`` reading into ``(float | None, unit | None)``."""
    if not isinstance(value, str):
        return None, None
    parts = value.split(None, 1)
    if len(parts) == 2:
        num_str, unit = parts[0], parts[1].strip()
    else:
        num_str, unit = value, None
    return _to_float(num_str), unit


def _to_float(number: str) -> float | None:
    """Convert a locale-formatted number string to ``float`` (or ``None``).

    A locale decimal comma is normalised to a dot before conversion. ``"-"``
    and empty strings yield ``None``.
    """
    s = number.strip()
    if not s or s == "-":
        return None
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def _require_str(node: Mapping[str, Any], key: str, where: str) -> str:
    """Return ``node[key]`` if it is a ``str``, else raise :class:`OHMDataError`."""
    val = node.get(key)
    if not isinstance(val, str):
        raise OHMDataError(f"Missing or invalid '{key}' at {where}")
    return val


def _require_list(node: Mapping[str, Any], key: str, where: str) -> list[Any]:
    """Return ``node[key]`` if it is a ``list``, else raise :class:`OHMDataError`."""
    val = node.get(key)
    if not isinstance(val, list):
        raise OHMDataError(f"Missing or invalid '{key}' at {where}")
    return val
