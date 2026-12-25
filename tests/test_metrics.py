import pytest

from delivery_simulator import (
    DeliverySimulation, Driver, EuclideanTravelTime, Order, Position,
    calculate_metrics,
)


def test_partial_delivery_counts_pickup_wait_and_clipped_utilization() -> None:
    driver = Driver(1, Position(0, 0))
    order = Order(10, 1, Position(3, 4), Position(6, 8))
    simulation = DeliverySimulation([driver], [order], EuclideanTravelTime(60))
    simulation.run_until(10)

    result = calculate_metrics(simulation)

    assert result.mean_order_to_pickup_minutes == 7
    assert result.p95_order_to_pickup_minutes == 7
    assert result.mean_order_to_delivery_minutes is None
    assert result.completed_orders == 0
    assert result.unfinished_orders == 1
    assert result.unfinished_by_status == {"pending": 0, "assigned": 0, "picked_up": 1}
    assert result.driver_utilization == pytest.approx(0.7)
    assert result.empty_travel_miles == 5
    assert result.policy_calls == 1
    assert result.policy_runtime_ms >= 0


def test_completed_order_and_nearest_rank_p95() -> None:
    driver = Driver(1, Position(0, 0))
    orders = [Order(index, 0, Position(0, 0), Position(0, 0))
              for index in range(1, 21)]
    simulation = DeliverySimulation([driver], orders, EuclideanTravelTime(60))
    simulation.run_until(58)

    result = calculate_metrics(simulation)

    assert result.completed_orders == 20
    assert result.unfinished_orders == 0
    assert result.mean_order_to_pickup_minutes == 28.5
    assert result.p95_order_to_pickup_minutes == 54
    assert result.mean_order_to_delivery_minutes == 28.5
    assert result.p95_order_to_delivery_minutes == 54
    assert result.driver_utilization == 0


def test_completed_trip_utilization_ends_at_dropoff() -> None:
    driver = Driver(1, Position(0, 0))
    order = Order(10, 1, Position(3, 4), Position(6, 8))
    simulation = DeliverySimulation([driver], [order], EuclideanTravelTime(60))
    simulation.run_until(15)

    result = calculate_metrics(simulation)

    assert result.completed_orders == 1
    assert result.mean_order_to_delivery_minutes == 12
    assert result.driver_utilization == pytest.approx(10 / 15)


def test_empty_run_has_unavailable_time_and_utilization_metrics() -> None:
    simulation = DeliverySimulation([], [], EuclideanTravelTime(60))
    with pytest.raises(ValueError, match="must finish"):
        calculate_metrics(simulation)

    simulation.run_until(10)
    result = calculate_metrics(simulation)
    assert result.mean_order_to_pickup_minutes is None
    assert result.p95_order_to_delivery_minutes is None
    assert result.driver_utilization is None
    assert result.completed_orders == result.unfinished_orders == 0
    assert result.policy_calls == 0
