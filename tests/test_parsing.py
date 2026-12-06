"""Tests for :mod:`pyopenhwmon.parsing`."""

import json
from typing import Any

import pytest
from pyopenhwmon.exceptions import OHMDataError
from pyopenhwmon.parsing import parse_data


def test_parse_valid(valid_payload: str) -> None:
    data = parse_data(json.loads(valid_payload))
    assert data.root_name == "Sensor"
    assert len(data.computers) == 2
    assert data.computers[0].name == "TEST-PC"
    assert data.computers[1].name == "NAS"
    assert len(data.sensors) == 7

    cpu1 = data.sensors[0]
    assert cpu1.name == "CPU Core #1"
    assert cpu1.value == 31.0
    assert cpu1.unit == "°C"
    assert cpu1.min_value == 0.0
    assert cpu1.max_value == 100.0
    assert cpu1.raw_value == "31.0 °C"
    assert cpu1.computer == "TEST-PC"
    assert cpu1.path == (0, 0, 0, 0)
    assert cpu1.unique_id == ("TEST-PC/Intel Core i7-7700/Temperatures/CPU Core #1")
    assert cpu1.name_path == (
        "TEST-PC",
        "Intel Core i7-7700",
        "Temperatures",
        "CPU Core #1",
    )


def test_parse_comma_decimal(valid_payload: str) -> None:
    data = parse_data(json.loads(valid_payload))
    cpu2 = data.sensors[1]
    assert cpu2.value == 29.0
    assert cpu2.unit == "°C"
    assert cpu2.raw_value == "29,0 °C"


def test_parse_dash_value_no_reading(valid_payload: str) -> None:
    data = parse_data(json.loads(valid_payload))
    # "CPU Core #3" has Value "-" (no reading) so it is included with value=None.
    core3 = next(s for s in data.sensors if s.name == "CPU Core #3")
    assert core3.value is None
    assert core3.unit is None
    assert core3.min_value is None
    assert core3.max_value is None
    assert core3.raw_value == "-"


def test_parse_units(valid_payload: str) -> None:
    data = parse_data(json.loads(valid_payload))
    units = {s.unique_id: s.unit for s in data.sensors}
    assert units["TEST-PC/Intel Core i7-7700/Clock Speeds/CPU Core #1"] == "MHz"
    assert units["TEST-PC/Intel Core i7-7700/Load/CPU Total"] == "%"
    assert units["TEST-PC/Memory/Memory/Used"] == "GB"
    assert units["NAS/Disk/Health/Temperature"] == "°C"


def test_parse_paths(valid_payload: str) -> None:
    data = parse_data(json.loads(valid_payload))
    paths = {s.unique_id: s.path for s in data.sensors}
    assert paths["TEST-PC/Intel Core i7-7700/Temperatures/CPU Core #2"] == (
        0,
        0,
        0,
        1,
    )
    assert paths["TEST-PC/Memory/Memory/Used"] == (0, 1, 0, 0)
    assert paths["NAS/Disk/Health/Temperature"] == (1, 0, 0, 0)


def test_parse_name_path_invariant(valid_payload: str) -> None:
    data = parse_data(json.loads(valid_payload))
    for sensor in data.sensors:
        assert "/".join(sensor.name_path) == sensor.unique_id
        assert sensor.name_path[0] == sensor.computer
        assert sensor.name_path[-1] == sensor.name


def test_parse_name_path_with_slash() -> None:
    payload: dict[str, Any] = {
        "Text": "Sensor",
        "Children": [
            {
                "Text": "PC/Server",
                "Children": [
                    {
                        "Text": "Cat",
                        "Children": [
                            {
                                "Text": "S",
                                "Value": "1.0 °C",
                                "Min": "",
                                "Max": "",
                                "Children": [],
                            }
                        ],
                    }
                ],
            }
        ],
    }
    data = parse_data(payload)
    assert len(data.sensors) == 1
    sensor = data.sensors[0]
    # The slash in the computer name stays a single name_path element,
    # whereas unique_id.split("/") would yield four parts.
    assert sensor.name_path == ("PC/Server", "Cat", "S")
    assert sensor.computer == "PC/Server"
    assert sensor.unique_id == "PC/Server/Cat/S"
    assert len(sensor.unique_id.split("/")) == 4


def test_parse_null() -> None:
    with pytest.raises(OHMDataError):
        parse_data(None)


def test_parse_list() -> None:
    with pytest.raises(OHMDataError):
        parse_data([])


def test_parse_string() -> None:
    with pytest.raises(OHMDataError):
        parse_data("not a dict")


def test_parse_missing_root_text() -> None:
    with pytest.raises(OHMDataError):
        parse_data({"Children": []})


def test_parse_missing_root_children() -> None:
    with pytest.raises(OHMDataError):
        parse_data({"Text": "Sensor"})


def test_parse_root_children_not_list() -> None:
    with pytest.raises(OHMDataError):
        parse_data({"Text": "Sensor", "Children": "nope"})


def test_parse_unparseable_value() -> None:
    payload = _single_sensor("abc °C")
    data = parse_data(payload)
    assert len(data.sensors) == 1
    assert data.sensors[0].value is None
    assert data.sensors[0].unit == "°C"


def test_parse_empty_value_not_sensor() -> None:
    payload = _single_sensor("")
    data = parse_data(payload)
    assert len(data.sensors) == 0


def test_parse_min_max() -> None:
    payload = _single_sensor("31.0 °C", min_val="10.0 °C", max_val="90.0 °C")
    data = parse_data(payload)
    sensor = data.sensors[0]
    assert sensor.min_value == 10.0
    assert sensor.max_value == 90.0


def test_parse_min_max_empty() -> None:
    payload = _single_sensor("31.0 °C", min_val="", max_val="")
    data = parse_data(payload)
    sensor = data.sensors[0]
    assert sensor.min_value is None
    assert sensor.max_value is None


def test_parse_dash_value_with_min_max() -> None:
    payload = _single_sensor("-", min_val="10.0 °C", max_val="90.0 °C")
    data = parse_data(payload)
    sensor = data.sensors[0]
    assert sensor.value is None
    assert sensor.unit is None
    assert sensor.min_value == 10.0
    assert sensor.max_value == 90.0
    assert sensor.raw_value == "-"


def test_parse_non_str_value_not_sensor() -> None:
    payload: dict[str, Any] = {
        "Text": "Sensor",
        "Children": [
            {
                "Text": "PC",
                "Children": [
                    {
                        "Text": "Cat",
                        "Children": [
                            {
                                "Text": "S",
                                "Value": 123,
                                "Min": "",
                                "Max": "",
                                "Children": [],
                            }
                        ],
                    }
                ],
            }
        ],
    }
    data = parse_data(payload)
    assert len(data.sensors) == 0


def test_parse_tolerant_non_dict_node() -> None:
    payload: dict[str, Any] = {
        "Text": "Sensor",
        "Children": [
            {
                "Text": "PC",
                "Children": [
                    "not a dict",
                    {
                        "Text": "Cat",
                        "Children": [
                            {"Text": "S", "Value": "1.0 °C", "Children": []},
                        ],
                    },
                ],
            }
        ],
    }
    data = parse_data(payload)
    assert len(data.sensors) == 1
    assert data.sensors[0].name == "S"
    assert data.sensors[0].unique_id == "PC/Cat/S"


def test_parse_tolerant_missing_text_branch() -> None:
    payload: dict[str, Any] = {
        "Text": "Sensor",
        "Children": [
            {
                "Text": "PC",
                "Children": [
                    {
                        "Children": [
                            {"Text": "S", "Value": "1.0 °C", "Children": []},
                        ],
                    }
                ],
            }
        ],
    }
    data = parse_data(payload)
    # The branch without a Text name is skipped, so no sensors are found.
    assert len(data.sensors) == 0


def test_parse_computer_without_text_skipped() -> None:
    payload: dict[str, Any] = {
        "Text": "Sensor",
        "Children": [
            {"Children": []},
            {
                "Text": "PC",
                "Children": [
                    {
                        "Text": "Cat",
                        "Children": [
                            {"Text": "S", "Value": "1.0 °C", "Children": []},
                        ],
                    }
                ],
            },
        ],
    }
    data = parse_data(payload)
    assert len(data.computers) == 1
    assert data.computers[0].name == "PC"
    assert len(data.sensors) == 1


def test_parse_computer_non_dict_skipped() -> None:
    payload: dict[str, Any] = {
        "Text": "Sensor",
        "Children": [
            "not a dict",
            {
                "Text": "PC",
                "Children": [
                    {
                        "Text": "Cat",
                        "Children": [
                            {"Text": "S", "Value": "1.0 °C", "Children": []},
                        ],
                    }
                ],
            },
        ],
    }
    data = parse_data(payload)
    assert len(data.computers) == 1
    assert data.computers[0].name == "PC"
    assert len(data.sensors) == 1


def test_parse_computer_children_not_list() -> None:
    payload: dict[str, Any] = {
        "Text": "Sensor",
        "Children": [
            {
                "Text": "PC",
                "Children": "not a list",
            }
        ],
    }
    data = parse_data(payload)
    assert len(data.computers) == 1
    assert len(data.sensors) == 0


def test_parse_empty_tree() -> None:
    payload: dict[str, Any] = {"Text": "Sensor", "Children": []}
    data = parse_data(payload)
    assert data.root_name == "Sensor"
    assert data.computers == ()
    assert data.sensors == ()


def _single_sensor(
    value: str,
    min_val: str = "",
    max_val: str = "",
) -> dict[str, Any]:
    """Build a minimal payload with a single sensor leaf."""
    return {
        "Text": "Sensor",
        "Children": [
            {
                "Text": "PC",
                "Children": [
                    {
                        "Text": "Cat",
                        "Children": [
                            {
                                "Text": "S",
                                "Value": value,
                                "Min": min_val,
                                "Max": max_val,
                                "Children": [],
                            }
                        ],
                    }
                ],
            }
        ],
    }
