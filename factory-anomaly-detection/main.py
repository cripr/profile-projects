# Factory anomaly detection
# 1. read options
# 2. simulate one machine
# 3. save the readings to a CSV file
# 4. draw them too, if a plot file was given
# 5. look for the fault with the fixed limits detector, if asked

import argparse
import csv

import numpy as np

from detectors.fixed_limits import FixedLimits
from plots import save_plot
from simulator.machine import FAULTS, SENSORS, simulate


def get_options():
    parser = argparse.ArgumentParser(description="Simulate factory sensor readings")
    parser.add_argument("--fault", choices=FAULTS, default="none")
    parser.add_argument("--readings", type=int, default=1000)
    parser.add_argument("--start", type=int, default=700, help="reading where the fault begins")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", default="readings.csv")
    parser.add_argument("--plot", help="also save a picture, for example readings.png")
    parser.add_argument("--detect", action="store_true", help="look for the fault")
    return parser.parse_args()


def save_csv(path, readings, labels):
    with open(path, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["time"] + SENSORS + ["label"])
        for i in range(len(readings)):
            values = [f"{value:.3f}" for value in readings[i]]
            writer.writerow([i] + values + [labels[i]])


def print_alarms(readings, labels, seed):
    # learn from a different normal run, so the detector never sees the test data
    normal_readings, _ = simulate(seed=seed + 1)
    detector = FixedLimits()
    detector.fit(normal_readings)

    alarms = detector.detect(readings)
    alarm_times = np.flatnonzero(alarms.any(axis=1))
    if len(alarm_times) == 0:
        print("Fixed limits: no alarm")
        return

    first = alarm_times[0]
    sensors = [SENSORS[i] for i in np.flatnonzero(alarms[first])]
    num_false = np.count_nonzero(labels[alarm_times] == 0)
    print(f"Fixed limits: first alarm at reading {first} ({', '.join(sensors)})")
    print(f"  {len(alarm_times)} alarms in total, {num_false} of them false")


def main():
    options = get_options()
    readings, labels = simulate(options.readings, options.fault, options.start, options.seed)
    save_csv(options.output, readings, labels)
    print(f"Saved {len(readings)} readings to {options.output} ({labels.sum()} faulty)")

    if options.plot:
        save_plot(options.plot, readings, labels, f"Simulated machine, fault: {options.fault}")
        print(f"Saved plot to {options.plot}")

    if options.detect:
        print_alarms(readings, labels, options.seed)


if __name__ == "__main__":
    main()
