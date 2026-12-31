import sys

import pytest

import main
from plots import UNITS, save_plot
from simulator.machine import FAULTS, SENSORS, simulate

# every PNG file begins with these bytes
PNG_START = b"\x89PNG"


def test_every_sensor_has_a_unit():
    assert len(UNITS) == len(SENSORS)


# includes "none", which has nothing to shade
@pytest.mark.parametrize("fault", FAULTS)
def test_plot_is_saved_as_png(tmp_path, fault):
    path = tmp_path / "plot.png"
    readings, labels = simulate(fault=fault)
    save_plot(path, readings, labels, fault)
    assert path.read_bytes().startswith(PNG_START)


def test_fault_on_the_last_reading_can_be_plotted(tmp_path):
    path = tmp_path / "plot.png"
    readings, labels = simulate(num_readings=100, fault="frozen_sensor", start=99)
    save_plot(path, readings, labels, "short fault")
    assert path.exists()


# the plot is optional, the CSV file is always saved
@pytest.mark.parametrize("with_plot", [True, False])
def test_command_line_saves_the_right_files(tmp_path, monkeypatch, with_plot):
    csv_path = tmp_path / "readings.csv"
    plot_path = tmp_path / "readings.png"
    arguments = ["main.py", "--fault", "overheating", "--output", str(csv_path)]
    if with_plot:
        arguments += ["--plot", str(plot_path)]
    monkeypatch.setattr(sys, "argv", arguments)

    main.main()
    assert csv_path.exists()
    assert plot_path.exists() == with_plot
