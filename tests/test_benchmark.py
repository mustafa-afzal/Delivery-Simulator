from dataclasses import replace

import pytest

from delivery_simulator.benchmark import POLICIES, run_benchmark
from delivery_simulator.scenarios import ScenarioSettings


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
