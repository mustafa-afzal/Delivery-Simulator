import math

import pytest

from delivery_simulator import (
    DeliverySimulation, Driver, GridRoadTravelTime, Order, Position,
    ScenarioSettings, generate_scenario,
)


def test_grid_route_uses_connected_streets_and_is_deterministic() -> None:
    travel = GridRoadTravelTime(city_size_miles=4, speed_mph=15)
    start, end = Position(0, 0), Position(2, 1)
    route = travel.route(start, end)

    assert route.waypoints[0] == start
    assert route.waypoints[-1] == end
    assert route.distance_miles == 3
    assert route.duration_minutes == 12
    assert route.distance_miles > math.hypot(2, 1)
    assert all(abs(a.x - b.x) + abs(a.y - b.y) == 1
               for a, b in zip(route.waypoints, route.waypoints[1:]))
    assert travel.route(start, end) == route
    assert travel.miles(start, end) == 3
    assert travel.minutes(start, end) == 12


def test_grid_route_rejects_off_road_points_and_handles_same_node() -> None:
    travel = GridRoadTravelTime(city_size_miles=4)
    assert travel.route(Position(2, 2), Position(2, 2)).waypoints == (Position(2, 2),)
    assert travel.minutes(Position(2, 2), Position(2, 2)) == 0
    with pytest.raises(ValueError, match="intersections"):
        travel.route(Position(0.5, 0), Position(2, 1))
    with pytest.raises(ValueError, match="intersections"):
        travel.route(Position(0, 0), Position(5, 1))
    with pytest.raises(ValueError, match="whole number"):
        ScenarioSettings(10, city_size_miles=4.5, location_mode="road_grid")


def test_grid_scenario_places_every_point_on_roads_reproducibly() -> None:
    settings = ScenarioSettings(40, fleet_size=5, city_size_miles=4,
                                duration_minutes=120, location_mode="road_grid")
    first = generate_scenario(settings, 42)
    assert first == generate_scenario(settings, 42)
    points = [driver.position for driver in first.drivers]
    points += [point for order in first.orders for point in (order.pickup, order.dropoff)]
    assert first.orders
    assert all(0 <= point.x <= 4 and 0 <= point.y <= 4
               and float(point.x).is_integer() and float(point.y).is_integer()
               for point in points)


def test_engine_times_and_waypoints_use_same_road_route() -> None:
    simulation = DeliverySimulation(
        [Driver(1, Position(0, 0))],
        [Order(1, 1, Position(2, 1), Position(2, 2))],
        GridRoadTravelTime(city_size_miles=4, speed_mph=15),
    )
    simulation.run_until(20)
    legs = [event for event in simulation.timeline if event["type"] == "leg_started"]

    assert simulation.assignment_history == [(3, 1, 1)]
    assert simulation.pickup_times == {1: 15}
    assert simulation.dropoff_times == {1: 19}
    assert simulation.empty_travel_miles == 3
    assert legs[0]["data"]["arrival_time_minutes"] == 15
    assert legs[1]["data"]["arrival_time_minutes"] == 19
    assert legs[0]["data"]["waypoints"][0] == [0, 0]
    assert legs[0]["data"]["waypoints"][-1] == [2, 1]
    for leg in legs:
        points = leg["data"]["waypoints"]
        assert all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1
                   for a, b in zip(points, points[1:]))
