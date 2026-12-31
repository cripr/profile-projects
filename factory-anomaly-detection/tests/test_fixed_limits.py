import sys

import numpy as np
import pytest

import main
from detectors.fixed_limits import FixedLimits
from simulator.machine import CURRENT, TEMPERATURE, VIBRATION, simulate


# detector that learned from a normal run with its own seed
@pytest.fixture
def detector():
    normal_readings, _ = simulate(seed=1)
    fixed_limits = FixedLimits()
    fixed_limits.fit(normal_readings)
    return fixed_limits


def test_limits_are_the_normal_range_plus_the_margin():
    fixed_limits = FixedLimits(margin=0.1)
    fixed_limits.fit(np.array([[0.0, 50.0], [10.0, 70.0]]))
    assert np.allclose(fixed_limits.low, [-1, 48])
    assert np.allclose(fixed_limits.high, [11, 72])


def test_only_values_outside_the_limits_are_flagged():
    fixed_limits = FixedLimits(margin=0)
    fixed_limits.fit(np.array([[0.0], [10.0]]))
    # a value exactly on a limit is still normal
    alarms = fixed_limits.detect(np.array([[-1.0], [0.0], [5.0], [10.0], [11.0]]))
    assert alarms[:, 0].tolist() == [True, False, False, False, True]


@pytest.mark.parametrize("fault, sensors", [
    ("overheating", [TEMPERATURE]),
    ("bearing_wear", [VIBRATION, CURRENT]),
])
def test_growing_fault_is_found_in_the_right_sensors(detector, fault, sensors):
    readings, _ = simulate(fault=fault, start=700)
    alarms = detector.detect(readings)
    assert np.flatnonzero(alarms[700:].any(axis=0)).tolist() == sensors


# the known weak spot of this detector
def test_frozen_sensor_is_missed(detector):
    readings, _ = simulate(fault="frozen_sensor", start=700)
    assert not detector.detect(readings)[700:].any()


def test_detect_needs_fit_first():
    with pytest.raises(ValueError):
        FixedLimits().detect(np.zeros((1, 3)))


@pytest.mark.parametrize("fault, expected", [
    ("overheating", "(temperature)"),
    ("frozen_sensor", "Fixed limits: no alarm"),
])
def test_command_line_prints_the_alarms(tmp_path, monkeypatch, capsys, fault, expected):
    output = str(tmp_path / "readings.csv")
    monkeypatch.setattr(sys, "argv", ["main.py", "--fault", fault, "--output", output, "--detect"])
    main.main()
    assert expected in capsys.readouterr().out


def test_alarms_before_the_fault_count_as_false(capsys):
    readings, labels = simulate(num_readings=100)
    readings[10, TEMPERATURE] = 200
    main.print_alarms(readings, labels, seed=0)
    output = capsys.readouterr().out
    assert "first alarm at reading 10 (temperature)" in output
    assert "1 alarms in total, 1 of them false" in output
