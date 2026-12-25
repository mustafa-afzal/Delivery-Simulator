import pytest

from delivery_simulator import (
    DeliverySimulation, Driver, DriverStatus, EuclideanTravelTime,
    Order, OrderStatus, Position,
)


def test_hand_calculated_delivery_timeline() -> None:
    driver = Driver(1, Position(0, 0))
    order = Order(10, 1, Position(3, 4), Position(6, 8))
    simulation = DeliverySimulation([driver], [order], EuclideanTravelTime(60))

    simulation.run_until(15)

    assert [entry for entry in simulation.history if entry[1] != "dispatch"] == [
        (1, "arrival", 10),
        (3, "assigned", 10),
        (8, "pickup", 10),
        (13, "dropoff", 10),
    ]
    assert simulation.clock.time == 15
    assert order.status is OrderStatus.DELIVERED
    assert driver.status is DriverStatus.AVAILABLE
    assert driver.position == order.dropoff


def test_arrival_and_dropoff_at_dispatch_time_are_processed_first() -> None:
    driver = Driver(1, Position(0, 0))
    first = Order(10, 1, Position(3, 4), Position(4, 4))
    second = Order(11, 9, Position(4, 4), Position(5, 4))
    simulation = DeliverySimulation([driver], [first, second], EuclideanTravelTime(60))

    simulation.run_until(9.1)

    at_nine = [kind for time, kind, _ in simulation.history if time == 9]
    assert at_nine == ["arrival", "dropoff", "dispatch", "assigned", "pickup"]
    assert first.status is OrderStatus.DELIVERED
    assert second.status is OrderStatus.PICKED_UP
    assert driver.current_order_id == second.id


def test_hard_cutoff_skips_arrival_and_dispatch_at_horizon() -> None:
    driver = Driver(1, Position(0, 0))
    order = Order(10, 3, Position(0, 0), Position(1, 0))
    simulation = DeliverySimulation([driver], [order], EuclideanTravelTime(60))

    simulation.run_until(3)

    assert order.id not in simulation.orders
    assert (3, "dispatch", None) not in simulation.history
    assert simulation.clock.time == 3


def test_dropoff_exactly_at_horizon_counts_as_delivered() -> None:
    driver = Driver(1, Position(0, 0))
    order = Order(10, 1, Position(3, 4), Position(4, 4))
    simulation = DeliverySimulation([driver], [order], EuclideanTravelTime(60))

    simulation.run_until(9)

    assert order.status is OrderStatus.DELIVERED
    assert (9, "dropoff", 10) in simulation.history
    assert (9, "dispatch", None) not in simulation.history


def test_horizon_leaves_later_events_unfinished() -> None:
    driver = Driver(1, Position(0, 0))
    order = Order(10, 1, Position(3, 4), Position(6, 8))
    simulation = DeliverySimulation([driver], [order], EuclideanTravelTime(60))

    simulation.run_until(10)

    assert order.status is OrderStatus.PICKED_UP
    assert driver.status is DriverStatus.DELIVERING
    assert driver.position == order.pickup
    assert simulation.clock.time == 10
    assert simulation.clock.events.next_time() == 13


def test_effective_speed_uses_miles_per_hour() -> None:
    travel = EuclideanTravelTime(15)
    assert travel.minutes(Position(0, 0), Position(3, 4)) == 20
    with pytest.raises(ValueError, match="positive"):
        EuclideanTravelTime(0)
