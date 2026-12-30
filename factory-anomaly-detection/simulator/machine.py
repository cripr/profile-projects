# Simulated machine
# 1. make normal readings: a work cycle plus random noise
# 2. add one fault from a chosen point until the end
# 3. label each reading: 0 = normal, 1 = faulty

import numpy as np

# order of the columns in the readings array
SENSORS = ["temperature", "vibration", "current"]
TEMPERATURE = 0
VIBRATION = 1
CURRENT = 2

FAULTS = ["none", "overheating", "bearing_wear", "frozen_sensor"]

# number of readings in one work cycle
CYCLE_LENGTH = 60


def make_normal(num_readings, rng):
    time = np.arange(num_readings)
    # load goes between 0 and 1 as the machine works and rests
    load = 0.5 + 0.5 * np.sin(2 * np.pi * time / CYCLE_LENGTH)

    readings = np.zeros((num_readings, len(SENSORS)))
    readings[:, TEMPERATURE] = 60 + 5 * load + rng.normal(0, 0.5, num_readings)
    readings[:, VIBRATION] = 2 + 0.5 * load + rng.normal(0, 0.1, num_readings)
    readings[:, CURRENT] = 10 + 4 * load + rng.normal(0, 0.2, num_readings)
    return readings


def add_fault(readings, fault, start):
    # goes from 0 to 1, so the fault gets worse over time
    growth = np.linspace(0, 1, len(readings) - start)

    if fault == "overheating":
        readings[start:, TEMPERATURE] += 25 * growth
    elif fault == "bearing_wear":
        readings[start:, VIBRATION] += 3 * growth
        readings[start:, CURRENT] += 1.5 * growth
    elif fault == "frozen_sensor":
        # keep repeating the last normal reading
        readings[start:] = readings[start - 1]


# same seed gives the same data, so results can be repeated
def simulate(num_readings=1000, fault="none", start=700, seed=0):
    if fault not in FAULTS:
        raise ValueError(f"unknown fault: {fault}")
    if fault != "none" and not 0 < start < num_readings:
        raise ValueError("fault must start after the first reading and before the end")

    rng = np.random.default_rng(seed)
    readings = make_normal(num_readings, rng)
    labels = np.zeros(num_readings, dtype=int)

    if fault != "none":
        add_fault(readings, fault, start)
        labels[start:] = 1

    return readings, labels
