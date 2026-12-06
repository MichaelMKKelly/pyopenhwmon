"""Tests for :mod:`pyopenhwmon.models`."""

import dataclasses

import pytest
from pyopenhwmon import Computer, OHMData, Sensor


def _sensor() -> Sensor:
    return Sensor(
        name="CPU Core #1",
        value=31.0,
        min_value=0.0,
        max_value=100.0,
        unit="°C",
        raw_value="31.0 °C",
        computer="TEST-PC",
        path=(0, 0, 0, 0),
        unique_id="TEST-PC/Intel Core i7-7700/Temperatures/CPU Core #1",
        name_path=(
            "TEST-PC",
            "Intel Core i7-7700",
            "Temperatures",
            "CPU Core #1",
        ),
    )


def test_sensor_fields() -> None:
    s = _sensor()
    assert s.name == "CPU Core #1"
    assert s.value == 31.0
    assert s.min_value == 0.0
    assert s.max_value == 100.0
    assert s.unit == "°C"
    assert s.raw_value == "31.0 °C"
    assert s.computer == "TEST-PC"
    assert s.path == (0, 0, 0, 0)
    assert s.unique_id == "TEST-PC/Intel Core i7-7700/Temperatures/CPU Core #1"
    assert s.name_path == (
        "TEST-PC",
        "Intel Core i7-7700",
        "Temperatures",
        "CPU Core #1",
    )


def test_sensor_frozen() -> None:
    s = _sensor()
    with pytest.raises(dataclasses.FrozenInstanceError):
        s.name = "other"  # type: ignore[misc]


def test_sensor_to_dict() -> None:
    s = _sensor()
    d = s.to_dict()
    assert d["name"] == "CPU Core #1"
    assert d["value"] == 31.0
    assert d["path"] == (0, 0, 0, 0)
    assert d["unique_id"] == "TEST-PC/Intel Core i7-7700/Temperatures/CPU Core #1"
    assert d["name_path"] == (
        "TEST-PC",
        "Intel Core i7-7700",
        "Temperatures",
        "CPU Core #1",
    )


def test_sensor_repr() -> None:
    s = _sensor()
    assert "CPU Core #1" in repr(s)


def test_computer_to_dict() -> None:
    c = Computer(name="TEST-PC", sensors=(_sensor(),))
    d = c.to_dict()
    assert d["name"] == "TEST-PC"
    sensors = d["sensors"]
    assert isinstance(sensors, tuple)
    assert len(sensors) == 1


def test_ohmdata_to_dict() -> None:
    s = _sensor()
    c = Computer(name="TEST-PC", sensors=(s,))
    data = OHMData(root_name="Sensor", computers=(c,), sensors=(s,))
    d = data.to_dict()
    assert d["root_name"] == "Sensor"
    computers = d["computers"]
    assert isinstance(computers, tuple)
    assert len(computers) == 1
    sensors = d["sensors"]
    assert isinstance(sensors, tuple)
    assert len(sensors) == 1
