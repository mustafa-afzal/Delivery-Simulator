import pytest

from dispatchlab import (
    DeliverySimulation, Driver, DriverCandidate, EuclideanTravelTime,
    OldestOrderGreedy, Order, OrderCandidate, OrderStatus, Position,
)


def test_greedy_serves_oldest_orders_with_nearest_remaining_driver() -> None:
    drivers = [Driver(1, Position(0, 0)), Driver(2, Position(10, 0))]
    orders = [
        Order(10, 1, Position(8, 0), Position(8, 1)),
        Order(11, 2, Position(1, 0), Position(1, 1)),
        Order(12, 3, Position(10, 0), Position(10, 1)),
    ]
    simulation = DeliverySimulation(drivers, orders, EuclideanTravelTime(60))

    simulation.run_until(3)

    assert simulation.assignment_history == [(3, 2, 10), (3, 1, 11)]
    assert orders[2].status is OrderStatus.PENDING
    assert len({driver_id for _, driver_id, _ in simulation.assignment_history}) == 2


def test_greedy_tie_uses_smallest_driver_id() -> None:
    policy = OldestOrderGreedy()
    pairs = policy.assignments(
        [DriverCandidate(2, Position(1, 0)), DriverCandidate(1, Position(-1, 0))],
        [OrderCandidate(10, 0, Position(0, 0))],
        EuclideanTravelTime(60),
    )
    assert pairs == [(1, 10)]


def test_oldest_order_is_chosen_before_globally_cheapest_pair() -> None:
    policy = OldestOrderGreedy()
    pairs = policy.assignments(
        [DriverCandidate(1, Position(0, 1)), DriverCandidate(2, Position(0, 2))],
        [OrderCandidate(10, 0, Position(0, 0)),
         OrderCandidate(11, 1, Position(0, 1))],
        EuclideanTravelTime(60),
    )
    assert pairs == [(1, 10), (2, 11)]


def test_engine_rejects_double_assignment_from_policy() -> None:
    class InvalidPolicy:
        def assignments(self, drivers, orders, travel):
            return [(1, 10), (1, 11)]

    simulation = DeliverySimulation(
        [Driver(1, Position(0, 0)), Driver(2, Position(1, 0))],
        [Order(10, 0, Position(0, 0), Position(0, 1)),
         Order(11, 0, Position(1, 0), Position(1, 1))],
        policy=InvalidPolicy(),
    )
    with pytest.raises(ValueError, match="invalid assignments"):
        simulation.run_until(3)
    assert all(order.status is OrderStatus.PENDING for order in simulation.incoming_orders)
