import random

import pytest

from delivery_simulator import (
    DEMAND_RATES_PER_HOUR, ScenarioSettings, generate_scenario,
)


def test_same_seed_recreates_identical_inputs_without_global_random_state() -> None:
    settings = ScenarioSettings(arrival_rate_per_hour=20)
    random.seed(123)
    before = random.getstate()

    first = generate_scenario(settings, seed=42)
    second = generate_scenario(settings, seed=42)

    assert first == second
    assert random.getstate() == before
    assert generate_scenario(settings, seed=43) != first


def test_generated_inputs_stay_within_city_and_before_cutoff() -> None:
    settings = ScenarioSettings(arrival_rate_per_hour=40, fleet_size=20,
                                city_size_miles=10, duration_minutes=480)
    scenario = generate_scenario(settings, seed=42)

    assert len(scenario.drivers) == 20
    assert scenario.orders
    assert [order.id for order in scenario.orders] == list(range(1, len(scenario.orders) + 1))
    assert all(0 < order.arrival_time < 480 for order in scenario.orders)
    assert all(left.arrival_time < right.arrival_time
               for left, right in zip(scenario.orders, scenario.orders[1:]))
    positions = [driver.position for driver in scenario.drivers]
    positions += [position for order in scenario.orders
                  for position in (order.pickup, order.dropoff)]
    assert all(0 <= position.x <= 10 and 0 <= position.y <= 10
               for position in positions)


def test_each_policy_gets_fresh_mutable_state() -> None:
    scenario = generate_scenario(ScenarioSettings(arrival_rate_per_hour=20,
                                                  fleet_size=2,
                                                  duration_minutes=30), seed=42)
    first_drivers, first_orders = scenario.fresh_state()
    second_drivers, second_orders = scenario.fresh_state()

    first_drivers[0].position = first_orders[0].pickup
    first_orders[0].assigned_driver_id = first_drivers[0].id

    assert first_drivers[0] is not second_drivers[0]
    assert first_orders[0] is not second_orders[0]
    assert second_drivers[0].position == scenario.drivers[0].position
    assert second_orders[0].assigned_driver_id is None


def test_zero_arrival_rate_creates_no_orders() -> None:
    scenario = generate_scenario(ScenarioSettings(arrival_rate_per_hour=0), seed=42)
    assert scenario.orders == ()


def test_named_demand_scenarios_only_change_arrival_rate() -> None:
    settings = [ScenarioSettings(rate) for rate in DEMAND_RATES_PER_HOUR.values()]
    assert [item.arrival_rate_per_hour for item in settings] == [10, 20, 40]
    assert len({(item.fleet_size, item.city_size_miles, item.duration_minutes)
                for item in settings}) == 1


@pytest.mark.parametrize("rate", [-1, float("inf"), float("nan")])
def test_invalid_arrival_rate_rejected(rate: float) -> None:
    with pytest.raises(ValueError, match="arrival rate"):
        ScenarioSettings(rate)
