import pytest

from delivery_simulator import (
    CheapestPairGreedy, DeliverySimulation, Driver, DriverCandidate, EuclideanTravelTime,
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

    simulation.run_until(3.1)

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
        simulation.run_until(3.1)
    assert all(order.status is OrderStatus.PENDING for order in simulation.incoming_orders)


def test_cheapest_pair_and_oldest_order_greedy_make_different_legal_assignments() -> None:
    drivers = [DriverCandidate(1, Position(0, 0)), DriverCandidate(2, Position(10, 0))]
    orders = [OrderCandidate(10, 1, Position(4, 0)), OrderCandidate(11, 2, Position(0, 0))]
    travel = EuclideanTravelTime(60)

    oldest_pairs = OldestOrderGreedy().assignments(drivers, orders, travel)
    cheapest_pairs = CheapestPairGreedy().assignments(drivers, orders, travel)

    assert oldest_pairs == [(1, 10), (2, 11)]
    assert cheapest_pairs == [(1, 11), (2, 10)]
    assert sum(travel.minutes(drivers[driver_id - 1].position, orders[order_id - 10].pickup)
               for driver_id, order_id in oldest_pairs) == 14
    assert sum(travel.minutes(drivers[driver_id - 1].position, orders[order_id - 10].pickup)
               for driver_id, order_id in cheapest_pairs) == 6


def test_cheapest_pair_tie_uses_driver_then_order_id() -> None:
    pairs = CheapestPairGreedy().assignments(
        [DriverCandidate(2, Position(0, 0)), DriverCandidate(1, Position(0, 0))],
        [OrderCandidate(11, 1, Position(0, 0)), OrderCandidate(10, 0, Position(0, 0))],
        EuclideanTravelTime(60),
    )
    assert pairs == [(1, 10), (2, 11)]


def test_both_greedy_policies_leave_newer_order_pending() -> None:
    for policy in (OldestOrderGreedy(), CheapestPairGreedy()):
        drivers = [Driver(1, Position(0, 0)), Driver(2, Position(10, 0))]
        orders = [
            Order(10, 1, Position(4, 0), Position(4, 1)),
            Order(11, 2, Position(0, 0), Position(0, 1)),
            Order(12, 3, Position(10, 0), Position(10, 1)),
        ]
        simulation = DeliverySimulation(drivers, orders, EuclideanTravelTime(60), policy=policy)
        simulation.run_until(3.1)
        assert {order_id for _, _, order_id in simulation.assignment_history} == {10, 11}
        assert orders[2].status is OrderStatus.PENDING
