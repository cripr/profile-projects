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

The data is simulated, so results on it do not prove the detector works in a real factory. A public dataset is part of the [roadmap](ROADMAP.md).

## How to run

```bash
pip install -r requirements.txt
python main.py --fault bearing_wear --output readings.csv
```

## Tests

```bash
python -m pytest
```

## How it is organized

```
main.py       reads options, saves simulated readings to a CSV file
simulator/    creates normal readings and adds faults
tests/        checks that each fault looks the way it should
```
