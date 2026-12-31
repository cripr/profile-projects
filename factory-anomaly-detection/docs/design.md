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

## Choices

- **Simulated data first.** The exact start of every fault is known, so detection delay can be measured. Real datasets often lack this.
- **The same seed gives the same data.** Every detector can be compared on identical readings.
- **Labels are only for scoring.** The planned detectors should learn from normal data, because real factories have few examples of failures.

## Limits

- Real sensors drift, lose readings and react to the room temperature. The simulator does none of this.
- Faults grow in a straight line, which is simpler than real wear.
- A smarter attacker could replay a whole recorded cycle instead of one value. That is not simulated yet.
