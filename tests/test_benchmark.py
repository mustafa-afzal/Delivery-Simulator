from dataclasses import replace

import pytest

from delivery_simulator.benchmark import POLICIES, render_markdown, run_benchmark
from delivery_simulator.delivery import DeliverySimulation
from delivery_simulator.metrics import calculate_metrics
from delivery_simulator.scenarios import ScenarioSettings, generate_scenario
from delivery_simulator.travel import GridRoadTravelTime


def test_each_policy_replays_the_same_inputs_for_each_seed() -> None:
    settings = {"small": ScenarioSettings(12, fleet_size=3,
                                          city_size_miles=2, duration_minutes=30)}
    report = run_benchmark(settings, (7, 8), speed_mph=60)

    assert len(report.runs) == 2 * len(POLICIES)
    for seed in report.seeds:
        matching = [run for run in report.runs if run.seed == seed]
        assert {run.policy for run in matching} == set(POLICIES)
        assert len({run.input_sha256 for run in matching}) == 1
        assert len({run.generated_orders for run in matching}) == 1
    assert report.runs[0].input_sha256 != report.runs[3].input_sha256


def test_repeated_benchmark_reproduces_simulated_metrics() -> None:
    settings = {"small": ScenarioSettings(20, fleet_size=2,
                                          city_size_miles=2, duration_minutes=30)}
    first = run_benchmark(settings, (42,), speed_mph=60)
    second = run_benchmark(settings, (42,), speed_mph=60)

    assert [replace(run.metrics, policy_runtime_ms=0) for run in first.runs] == [
        replace(run.metrics, policy_runtime_ms=0) for run in second.runs
    ]
    assert [run.input_sha256 for run in first.runs] == [
        run.input_sha256 for run in second.runs
    ]


def test_summary_averages_per_run_results() -> None:
    settings = {"small": ScenarioSettings(10, fleet_size=2,
                                          city_size_miles=1, duration_minutes=30)}
    report = run_benchmark(settings, (1, 2), speed_mph=60)
    for policy_name in POLICIES:
        runs = [run for run in report.runs if run.policy == policy_name]
        expected_completed = sum(run.metrics.completed_orders for run in runs) / 2
        assert report.summary["small"][policy_name]["completed_orders"] == expected_completed


def test_benchmark_requires_scenarios_and_seeds() -> None:
    with pytest.raises(ValueError, match="scenarios and seeds"):
        run_benchmark({}, (1,))
    with pytest.raises(ValueError, match="scenarios and seeds"):
        run_benchmark({"small": ScenarioSettings(1)}, ())


def test_road_benchmark_replays_independent_inputs_and_records_paired_deltas() -> None:
    config = ScenarioSettings(18, fleet_size=3, city_size_miles=4,
                              duration_minutes=90, location_mode="road_grid")
    report = run_benchmark({"road": config}, (1, 2), travel_model="road_grid")

    assert report.travel_model == "road_grid"
    assert len(report.runs) == 2 * len(POLICIES)
    for seed in report.seeds:
        matching = {run.policy: run for run in report.runs if run.seed == seed}
        assert len({run.input_sha256 for run in matching.values()}) == 1
        inputs = generate_scenario(config, seed)
        for name, policy_type in POLICIES.items():
            drivers, orders = inputs.fresh_state()
            simulation = DeliverySimulation(
                drivers, orders, GridRoadTravelTime(4), 3.0, policy_type())
            simulation.run_until(90)
            expected = calculate_metrics(simulation)
            assert replace(matching[name].metrics, policy_runtime_ms=0) == replace(
                expected, policy_runtime_ms=0)
        baseline = matching["oldest_order_greedy"].metrics
        for delta in (item for item in report.paired_deltas if item.seed == seed):
            actual = matching[delta.policy].metrics
            assert delta.mean_order_to_pickup_minutes == (
                actual.mean_order_to_pickup_minutes - baseline.mean_order_to_pickup_minutes
                if actual.mean_order_to_pickup_minutes is not None
                and baseline.mean_order_to_pickup_minutes is not None else None)
            assert delta.completed_orders == actual.completed_orders - baseline.completed_orders
            assert delta.empty_travel_miles == (
                actual.empty_travel_miles - baseline.empty_travel_miles)


def test_road_benchmark_rejects_continuous_locations() -> None:
    with pytest.raises(ValueError, match="road-grid scenario locations"):
        run_benchmark({"wrong": ScenarioSettings(5)}, (1,), travel_model="road_grid")


def test_report_handles_no_pickups_without_inventing_a_wait_time() -> None:
    config = ScenarioSettings(0, fleet_size=2, city_size_miles=2,
                              duration_minutes=10, location_mode="road_grid")
    report = run_benchmark({"empty": config}, (1,), travel_model="road_grid")
    text = render_markdown(report)
    assert "0/1" in text
    assert "—" in text
    assert all(run.metrics.mean_order_to_pickup_minutes is None for run in report.runs)
