import numpy as np
import pytest

from simulator.machine import CURRENT, TEMPERATURE, VIBRATION, simulate


def test_normal_data_has_no_faults():
    readings, labels = simulate(num_readings=500)
    assert readings.shape == (500, 3)
    assert labels.sum() == 0


def test_same_seed_gives_same_data():
    first, _ = simulate(seed=5)
    second, _ = simulate(seed=5)
    other, _ = simulate(seed=6)
    assert np.array_equal(first, second)
    assert not np.array_equal(first, other)


def test_labels_begin_where_the_fault_begins():
    _, labels = simulate(fault="overheating", start=700)
    assert labels[699] == 0
    assert labels[700] == 1
    assert labels.sum() == 300


# only the sensors that belong to the fault should change
@pytest.mark.parametrize("fault, changed", [
    ("overheating", [TEMPERATURE]),
    ("bearing_wear", [VIBRATION, CURRENT]),
])
def test_fault_changes_the_right_sensors(fault, changed):
    normal, _ = simulate()
    faulty, _ = simulate(fault=fault, start=700)
    assert np.array_equal(normal[:700], faulty[:700])
    for sensor in range(3):
        is_different = faulty[-1, sensor] > normal[-1, sensor]
        assert is_different == (sensor in changed)


def test_frozen_sensor_repeats_one_reading():
    readings, _ = simulate(fault="frozen_sensor", start=700)
    assert np.all(readings[700:] == readings[699])


@pytest.mark.parametrize("start", [0, 1000])
def test_bad_start_is_rejected(start):
    with pytest.raises(ValueError):
        simulate(fault="overheating", start=start)


def test_unknown_fault_is_rejected():
    with pytest.raises(ValueError):
        simulate(fault="fire")


# this is why fixed limits alone cannot find a frozen sensor
def test_frozen_sensor_stays_in_the_normal_range():
    readings, _ = simulate(fault="frozen_sensor", start=700)
    lowest = readings[:700].min(axis=0)
    highest = readings[:700].max(axis=0)
    assert np.all(readings[700:] >= lowest)
    assert np.all(readings[700:] <= highest)
