"""Assignment policies operate on read-only dispatch candidates."""

from dataclasses import dataclass
from typing import Protocol, Sequence

from .models import Position
from .travel import TravelTime


@dataclass(frozen=True)
class DriverCandidate:
    id: int
    position: Position


@dataclass(frozen=True)
class OrderCandidate:
    id: int
    arrival_time: float
    pickup: Position


class DispatchPolicy(Protocol):
    def assignments(
        self,
        drivers: Sequence[DriverCandidate],
        orders: Sequence[OrderCandidate],
        travel: TravelTime,
    ) -> list[tuple[int, int]]: ...


class OldestOrderGreedy:
    """Give each order, oldest first, its nearest remaining driver."""

    def assignments(
        self,
        drivers: Sequence[DriverCandidate],
        orders: Sequence[OrderCandidate],
        travel: TravelTime,
    ) -> list[tuple[int, int]]:
        remaining = {driver.id: driver for driver in drivers}
        result = []
        for order in sorted(orders, key=lambda item: (item.arrival_time, item.id)):
            if not remaining:
                break
            driver = min(
                remaining.values(),
                key=lambda item: (travel.minutes(item.position, order.pickup), item.id),
            )
            result.append((driver.id, order.id))
            del remaining[driver.id]
        return result
