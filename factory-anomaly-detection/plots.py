# Plots of simulated readings
# 1. draw one panel per sensor, because each has its own unit
# 2. shade the part where the fault is active
# 3. save the picture to a file

import matplotlib

# draw to a file, so it also works on a server without a screen
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from simulator.machine import SENSORS

# same order as SENSORS
UNITS = ["°C", "mm/s", "A"]

LINE_COLOR = "#2a78d6"
FAULT_COLOR = "#e3e2de"
TEXT_COLOR = "#52514e"


def save_plot(path, readings, labels, title):
    figure, panels = plt.subplots(
        len(SENSORS), 1, figsize=(9, 6), sharex=True, layout="constrained"
    )
    faulty_times = np.flatnonzero(labels)

    for sensor in range(len(SENSORS)):
        panel = panels[sensor]
        panel.plot(readings[:, sensor], color=LINE_COLOR, linewidth=1)
        panel.set_title(
            f"{SENSORS[sensor]} ({UNITS[sensor]})", loc="left", fontsize=10, color=TEXT_COLOR
        )
        panel.spines[["top", "right"]].set_visible(False)
        panel.margins(x=0)

        # a normal run has no faulty readings, so there is nothing to shade
        if len(faulty_times) > 0:
            panel.axvspan(faulty_times[0], faulty_times[-1], color=FAULT_COLOR, zorder=0)

    if len(faulty_times) > 0:
        panels[0].text(
            faulty_times[0], 1.02, " fault active", color=TEXT_COLOR, fontsize=9,
            transform=panels[0].get_xaxis_transform(),
        )

    panels[-1].set_xlabel("reading number")
    figure.suptitle(title)
    figure.savefig(path, dpi=110)
    # free the memory, matplotlib keeps figures open otherwise
    plt.close(figure)
