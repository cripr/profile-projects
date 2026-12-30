# Factory anomaly detection
# 1. read options
# 2. simulate one machine
# 3. save the readings to a CSV file

import argparse
import csv

from simulator.machine import FAULTS, SENSORS, simulate


def get_options():
    parser = argparse.ArgumentParser(description="Simulate factory sensor readings")
    parser.add_argument("--fault", choices=FAULTS, default="none")
    parser.add_argument("--readings", type=int, default=1000)
    parser.add_argument("--start", type=int, default=700, help="reading where the fault begins")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", default="readings.csv")
    return parser.parse_args()


def save_csv(path, readings, labels):
    with open(path, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["time"] + SENSORS + ["label"])
        for i in range(len(readings)):
            values = [f"{value:.3f}" for value in readings[i]]
            writer.writerow([i] + values + [labels[i]])


def main():
    options = get_options()
    readings, labels = simulate(options.readings, options.fault, options.start, options.seed)
    save_csv(options.output, readings, labels)
    print(f"Saved {len(readings)} readings to {options.output} ({labels.sum()} faulty)")


if __name__ == "__main__":
    main()
