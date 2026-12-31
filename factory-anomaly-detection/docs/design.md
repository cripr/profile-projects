# Design notes

## Normal readings

A machine works and rests in a cycle of 60 readings. One hidden value, the load, drives all three sensors, so they rise and fall together. Random noise is added to each sensor separately.

![Normal readings](normal.png)

The units and levels (about 60 °C, 2 mm/s, 10 A) are made up to look plausible. They do not come from a real machine.

## Faults

Each fault is active from a chosen reading until the end. The grey area in the plots shows it.

**Overheating:** only the temperature climbs. The first faulty readings still look normal, so the question is how early a detector notices.

![Overheating](overheating.png)

**Bearing wear:** vibration grows and the current rises a little, because a worn bearing makes the motor work harder. Two sensors change together, and the temperature stays normal.

![Bearing wear](bearing_wear.png)

**Frozen sensor:** the last normal reading repeats. This is what a broken sensor or a simple replay by an attacker would look like. Every value stays inside the normal range, so a fixed limit cannot see it. A detector has to notice that the cycle and the noise are gone.

![Frozen sensor](frozen_sensor.png)

## Fixed limits detector

This is the simplest detector, and the baseline for everything that comes later. It takes the lowest and highest value of each sensor in a normal run, then adds 10% of that range on both sides.

The extra room is a trade-off. Several margins were tried on 100 normal runs of 1000 readings, and on 100 runs of each fault:

| Margin | False alarms in 100,000 normal readings | Typical delay, overheating | Typical delay, bearing wear |
|---|---|---|---|
| 0% | 647 | 26 readings | 27 readings |
| 5% | 80 | 28 readings | 30 readings |
| 10% | 13 | 29 readings | 32 readings |
| 20% | 0 | 32.5 readings | 36.5 readings |

The delay is the median time from the start of the fault to the first alarm. With 10%, most false alarms are gone and the faults are found only a few readings later. These runs were also used to pick the margin, so the evaluation step has to use new ones.

The frozen sensor was never found with any margin. That is expected, and it is why the project needs detectors that look at more than one reading at a time.

## Choices

- **Simulated data first.** The exact start of every fault is known, so detection delay can be measured. Real datasets often lack this.
- **The same seed gives the same data.** Every detector can be compared on identical readings.
- **Labels are only for scoring.** The planned detectors should learn from normal data, because real factories have few examples of failures.

## Limits

- Real sensors drift, lose readings and react to the room temperature. The simulator does none of this.
- Faults grow in a straight line, which is simpler than real wear.
- A smarter attacker could replay a whole recorded cycle instead of one value. That is not simulated yet.
