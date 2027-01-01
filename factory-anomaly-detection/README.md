# Factory Anomaly Detection

Simulates sensor readings from a factory machine and looks for faults in them.

The simulator creates temperature, vibration and current readings with three kinds of faults:

| Fault | What happens |
|---|---|
| `overheating` | Temperature climbs slowly |
| `bearing_wear` | Vibration grows, current rises a little |
| `frozen_sensor` | Every reading repeats the same values |

The detector learns the normal range of each sensor and flags readings outside it. It finds `overheating` and `bearing_wear`, but not `frozen_sensor`, because those values stay in the normal range.

![Bearing wear](docs/bearing_wear.png)

All data is simulated, so this has not been tested on a real machine.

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
