"""Travel-time models. Coordinates are miles; results are simulated minutes."""

import math
from typing import Protocol

from .models import Position


class TravelTime(Protocol):
    def miles(self, start: Position, end: Position) -> float: ...
    def minutes(self, start: Position, end: Position) -> float: ...


class EuclideanTravelTime:
    def __init__(self, speed_mph: float = 15.0) -> None:
        if not math.isfinite(speed_mph) or speed_mph <= 0:
            raise ValueError("speed_mph must be finite and positive")
        self.speed_mph = speed_mph

    def miles(self, start: Position, end: Position) -> float:
        return math.hypot(end.x - start.x, end.y - start.y)

    def minutes(self, start: Position, end: Position) -> float:
        return self.miles(start, end) / self.speed_mph * 60
