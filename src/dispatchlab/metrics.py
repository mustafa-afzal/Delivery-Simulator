"""Outcome measures for a completed simulation run."""

from dataclasses import dataclass
import math

from .delivery import DeliverySimulation
from .models import OrderStatus


@dataclass(frozen=True)
class SimulationMetrics:
    mean_order_to_pickup_minutes: float | None
    p95_order_to_pickup_minutes: float | None
    mean_order_to_delivery_minutes: float | None
    p95_order_to_delivery_minutes: float | None
    completed_orders: int
    unfinished_orders: int
    unfinished_by_status: dict[str, int]
    driver_utilization: float | None
    empty_travel_miles: float
    policy_runtime_ms: float
    policy_calls: int


def _mean_and_p95(values: list[float]) -> tuple[float | None, float | None]:
    if not values:
        return None, None
    ranked = sorted(values)
    return sum(ranked) / len(ranked), ranked[math.ceil(0.95 * len(ranked)) - 1]


def calculate_metrics(simulation: DeliverySimulation) -> SimulationMetrics:
    """Summarize only arrivals and milestones reached by the run horizon."""
    horizon = simulation.horizon_minutes
    if horizon is None:
        raise ValueError("simulation must finish before metrics are calculated")

    pickup_waits = [time - simulation.orders[order_id].arrival_time
                    for order_id, time in simulation.pickup_times.items()]
    delivery_waits = [time - simulation.orders[order_id].arrival_time
                      for order_id, time in simulation.dropoff_times.items()]
    pickup_mean, pickup_p95 = _mean_and_p95(pickup_waits)
    delivery_mean, delivery_p95 = _mean_and_p95(delivery_waits)

    unfinished_by_status = {
        status.value: sum(order.status is status for order in simulation.orders.values())
        for status in (OrderStatus.PENDING, OrderStatus.ASSIGNED, OrderStatus.PICKED_UP)
    }
    busy_minutes = sum(
        simulation.dropoff_times.get(order_id, horizon) - assigned_time
        for assigned_time, _, order_id in simulation.assignment_history
    )
    total_driver_minutes = len(simulation.drivers) * horizon

    return SimulationMetrics(
        mean_order_to_pickup_minutes=pickup_mean,
        p95_order_to_pickup_minutes=pickup_p95,
        mean_order_to_delivery_minutes=delivery_mean,
        p95_order_to_delivery_minutes=delivery_p95,
        completed_orders=len(simulation.dropoff_times),
        unfinished_orders=sum(unfinished_by_status.values()),
        unfinished_by_status=unfinished_by_status,
        driver_utilization=(busy_minutes / total_driver_minutes
                            if total_driver_minutes else None),
        empty_travel_miles=simulation.empty_travel_miles,
        policy_runtime_ms=simulation.policy_runtime_ns / 1_000_000,
        policy_calls=simulation.policy_calls,
    )
