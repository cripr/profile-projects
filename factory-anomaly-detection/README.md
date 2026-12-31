# Factory Anomaly Detection

Detects failing machines and tampered sensor readings on a simulated factory line.

## Why

A bad reading on a factory line can mean two different things: the machine is failing, or someone is feeding the system false data. Simple limits like "alert above 90 degrees" catch neither one early. This project compares simple limits with a PyTorch model that learns what normal looks like.

## What works now

A simulator that creates temperature, vibration and current readings for one machine, with labeled faults:

| Fault | What happens |
|---|---|
| `overheating` | Temperature climbs slowly |
| `bearing_wear` | Vibration grows, current rises a little |
| `frozen_sensor` | Every reading repeats the same values, like a replayed signal |

A first detector, fixed limits, learns the normal range of each sensor and flags readings outside it. It finds `overheating` and `bearing_wear`, but not `frozen_sensor`, because repeated normal values never leave the normal range.

![Bearing wear: vibration climbs after reading 700](docs/bearing_wear.png)

The [design notes](docs/design.md) show a plot of every fault and explain the choices behind the simulator.

The data is simulated, so results on it do not prove the detector works in a real factory. A public dataset is part of the [roadmap](ROADMAP.md).

## How to run

```bash
pip install -r requirements.txt
python main.py --fault bearing_wear --output readings.csv
python main.py --fault bearing_wear --plot readings.png   # also draws the readings
python main.py --fault bearing_wear --detect              # looks for the fault
```

## Tests

```bash
python -m pytest
```

## How it is organized

```
main.py       reads options, saves simulated readings to a CSV file
plots.py      draws the readings and shades the faulty part
simulator/    creates normal readings and adds faults
detectors/    one file per detector
docs/         design notes and plots
tests/        checks the faults, the detectors, the plots and the command line
```
