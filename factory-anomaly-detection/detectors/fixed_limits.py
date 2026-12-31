# Fixed limits detector, the simplest baseline
# 1. learn the lowest and highest normal value of each sensor
# 2. widen that range a little, so noise does not cause alarms
# 3. flag every reading that is outside the range

import numpy as np

# extra room on each side, as a part of the normal range
MARGIN = 0.1


class FixedLimits:
    def __init__(self, margin=MARGIN):
        self.margin = margin
        self.low = None
        self.high = None

    # only give this normal readings, a fault would make the limits too wide
    def fit(self, normal_readings):
        lowest = normal_readings.min(axis=0)
        highest = normal_readings.max(axis=0)
        room = self.margin * (highest - lowest)
        self.low = lowest - room
        self.high = highest + room

    # returns True or False for every sensor of every reading,
    # so an alarm can say which sensor caused it
    def detect(self, readings):
        if self.low is None:
            raise ValueError("call fit with normal readings first")
        return (readings < self.low) | (readings > self.high)
