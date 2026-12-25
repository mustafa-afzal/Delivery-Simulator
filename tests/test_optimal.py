from itertools import permutations

import pytest

from delivery_simulator import (
    CheapestPairGreedy, DeliverySimulation, Driver, DriverCandidate,
    EuclideanTravelTime, OptimalMatching, Order, OrderCandidate, OrderStatus,
    Position,
)


def total_minutes(pairs, drivers, orders, travel):
    driver_positions = {driver.id: driver.position for driver in drivers}
    pickups = {order.id: order.pickup for order in orders}
    return sum(travel.minutes(driver_positions[driver_id], pickups[order_id])
               for driver_id, order_id in pairs)


def test_optimal_can_skip_cheapest_individual_pair() -> None:
    drivers = [DriverCandidate(1, Position(0, 0)), DriverCandidate(2, Position(4, 0))]
    orders = [OrderCandidate(10, 0, Position(0.5, 0)),
              OrderCandidate(11, 1, Position(-1, 0))]
    travel = EuclideanTravelTime(60)

    greedy = CheapestPairGreedy().assignments(drivers, orders, travel)
    optimal = OptimalMatching().assignments(drivers, orders, travel)

    assert greedy == [(1, 10), (2, 11)]
    assert set(optimal) == {(1, 11), (2, 10)}
    assert total_minutes(greedy, drivers, orders, travel) == 5.5
    assert total_minutes(optimal, drivers, orders, travel) == 4.5


def test_optimal_cost_matches_independent_brute_force_for_small_case() -> None:
    drivers = [DriverCandidate(7, Position(0, 0)),
               DriverCandidate(3, Position(4, 3)),
               DriverCandidate(9, Position(8, 0))]
    orders = [OrderCandidate(21, 0, Position(1, 2)),
              OrderCandidate(22, 1, Position(5, 0)),
              OrderCandidate(23, 2, Position(7, 3))]
    travel = EuclideanTravelTime(15)

    pairs = OptimalMatching().assignments(drivers, orders, travel)
    minimum = min(
        sum(travel.minutes(driver.position, order.pickup)
            for driver, order in zip(drivers, ordering))
        for ordering in permutations(orders)
    )

    assert len(pairs) == 3
    assert len({driver_id for driver_id, _ in pairs}) == 3
    assert len({order_id for _, order_id in pairs}) == 3
    assert total_minutes(pairs, drivers, orders, travel) == pytest.approx(minimum)


def test_rectangular_matching_and_empty_inputs() -> None:
    travel = EuclideanTravelTime(60)
    drivers = [DriverCandidate(1, Position(0, 0)),
               DriverCandidate(2, Position(10, 0)),
               DriverCandidate(3, Position(20, 0))]
    orders = [OrderCandidate(10, 0, Position(1, 0)),
              OrderCandidate(11, 0, Position(19, 0))]
    policy = OptimalMatching()
    assert set(policy.assignments(drivers, orders, travel)) == {(1, 10), (3, 11)}
    assert policy.assignments([], orders, travel) == []
    assert policy.assignments(drivers, [], travel) == []


def test_engine_gives_optimal_only_oldest_eligible_orders() -> None:
    drivers = [Driver(1, Position(0, 0)), Driver(2, Position(10, 0))]
    orders = [Order(10, 0, Position(4, 0), Position(4, 1)),
              Order(11, 1, Position(0, 0), Position(0, 1)),
              Order(12, 2, Position(10, 0), Position(10, 1))]
    simulation = DeliverySimulation(drivers, orders, EuclideanTravelTime(60),
                                    policy=OptimalMatching())

    simulation.run_until(3.1)

    assert {order_id for _, _, order_id in simulation.assignment_history} == {10, 11}
    assert orders[2].status is OrderStatus.PENDING
