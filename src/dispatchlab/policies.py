"""Assignment policies operate on read-only dispatch candidates."""

from dataclasses import dataclass
from typing import Protocol, Sequence

from scipy.optimize import linear_sum_assignment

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


class CheapestPairGreedy:
    """Repeatedly choose the cheapest remaining driver/order pair."""

    def assignments(
        self,
        drivers: Sequence[DriverCandidate],
        orders: Sequence[OrderCandidate],
        travel: TravelTime,
    ) -> list[tuple[int, int]]:
        ranked_pairs = sorted(
            (travel.minutes(driver.position, order.pickup), driver.id, order.id)
            for driver in drivers
            for order in orders
        )
        used_drivers: set[int] = set()
        used_orders: set[int] = set()
        result = []
        for _, driver_id, order_id in ranked_pairs:
            if driver_id in used_drivers or order_id in used_orders:
                continue
            result.append((driver_id, order_id))
            used_drivers.add(driver_id)
            used_orders.add(order_id)
            if len(result) == min(len(drivers), len(orders)):
                break
        return result


class OptimalMatching:
    """Minimize total pickup time for the current dispatch candidates."""

    def assignments(
        self,
        drivers: Sequence[DriverCandidate],
        orders: Sequence[OrderCandidate],
        travel: TravelTime,
    ) -> list[tuple[int, int]]:
        if not drivers or not orders:
            return []
        costs = [
            [travel.minutes(driver.position, order.pickup) for order in orders]
            for driver in drivers
        ]
        driver_rows, order_columns = linear_sum_assignment(costs)
        return [
            (drivers[row].id, orders[column].id)
            for row, column in zip(driver_rows, order_columns)
        ]
