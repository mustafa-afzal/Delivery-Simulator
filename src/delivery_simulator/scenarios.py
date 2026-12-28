"""Reproducible synthetic inputs for policy comparisons."""

from dataclasses import dataclass
import math
import random
from typing import Literal

from .models import Driver, Order, Position


DEMAND_RATES_PER_HOUR = {"low": 10.0, "medium": 20.0, "high": 40.0}
LIVE_DEMAND_RATES_PER_HOUR = {"low": 3.0, "medium": 6.0, "high": 7.0}


@dataclass(frozen=True)
class ScenarioSettings:
    arrival_rate_per_hour: float
    fleet_size: int = 20
    city_size_miles: float = 10.0
    duration_minutes: float = 480.0
    location_mode: Literal["uniform", "road_grid"] = "uniform"

    def __post_init__(self) -> None:
        if not math.isfinite(self.arrival_rate_per_hour) or self.arrival_rate_per_hour < 0:
            raise ValueError("arrival rate must be finite and nonnegative")
        if self.fleet_size < 0:
            raise ValueError("fleet size must be nonnegative")
        if not math.isfinite(self.city_size_miles) or self.city_size_miles <= 0:
            raise ValueError("city size must be finite and positive")
        if not math.isfinite(self.duration_minutes) or self.duration_minutes <= 0:
            raise ValueError("duration must be finite and positive")
        if self.location_mode == "road_grid" and not float(self.city_size_miles).is_integer():
            raise ValueError("road-grid city size must be a whole number of miles")


@dataclass(frozen=True)
class DriverInput:
    id: int
    position: Position


@dataclass(frozen=True)
class OrderInput:
    id: int
    arrival_time: float
    pickup: Position
    dropoff: Position


@dataclass(frozen=True)
class ScenarioInput:
    settings: ScenarioSettings
    seed: int
    drivers: tuple[DriverInput, ...]
    orders: tuple[OrderInput, ...]

    def fresh_state(self) -> tuple[list[Driver], list[Order]]:
        """Build independent mutable models for one policy run."""
        drivers = [Driver(item.id, item.position) for item in self.drivers]
        orders = [Order(item.id, item.arrival_time, item.pickup, item.dropoff)
                  for item in self.orders]
        return drivers, orders


def generate_scenario(settings: ScenarioSettings, seed: int) -> ScenarioInput:
    rng = random.Random(seed)

    def point() -> Position:
        if settings.location_mode == "road_grid":
            limit = int(settings.city_size_miles) + 1
            return Position(rng.randrange(limit), rng.randrange(limit))
        return Position(rng.uniform(0, settings.city_size_miles),
                        rng.uniform(0, settings.city_size_miles))

    drivers = tuple(DriverInput(index + 1, point())
                    for index in range(settings.fleet_size))
    orders = []
    if settings.arrival_rate_per_hour > 0:
        minutes = 0.0
        rate_per_minute = settings.arrival_rate_per_hour / 60
        while True:
            minutes += rng.expovariate(rate_per_minute)
            if minutes >= settings.duration_minutes:
                break
            orders.append(OrderInput(len(orders) + 1, minutes, point(), point()))
    return ScenarioInput(settings, seed, drivers, tuple(orders))
