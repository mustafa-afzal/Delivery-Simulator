"""Replay identical synthetic inputs across dispatch policies."""

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
from statistics import mean

from .delivery import DeliverySimulation
from .metrics import SimulationMetrics, calculate_metrics
from .policies import CheapestPairGreedy, OldestOrderGreedy, OptimalMatching
from .scenarios import (
    DEMAND_RATES_PER_HOUR, ScenarioInput, ScenarioSettings, generate_scenario,
)
from .travel import EuclideanTravelTime


POLICIES = {
    "oldest_order_greedy": OldestOrderGreedy,
    "cheapest_pair_greedy": CheapestPairGreedy,
    "optimal_matching": OptimalMatching,
}


@dataclass(frozen=True)
class BenchmarkRun:
    scenario: str
    seed: int
    policy: str
    input_sha256: str
    generated_orders: int
    metrics: SimulationMetrics


@dataclass(frozen=True)
class BenchmarkReport:
    settings: dict[str, ScenarioSettings]
    seeds: tuple[int, ...]
    speed_mph: float
    dispatch_interval_minutes: float
    runs: tuple[BenchmarkRun, ...]
    summary: dict[str, dict[str, dict[str, float | None]]]


def _input_digest(inputs: ScenarioInput) -> str:
    data = json.dumps(asdict(inputs), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _mean_or_none(values: list[float | None]) -> float | None:
    observed = [value for value in values if value is not None]
    return mean(observed) if observed else None


def run_benchmark(
    settings: dict[str, ScenarioSettings],
    seeds: tuple[int, ...],
    speed_mph: float = 15.0,
    dispatch_interval_minutes: float = 3.0,
) -> BenchmarkReport:
    if not settings or not seeds:
        raise ValueError("benchmark needs scenarios and seeds")
    travel = EuclideanTravelTime(speed_mph)
    runs = []
    for scenario_name, config in settings.items():
        for seed in seeds:
            inputs = generate_scenario(config, seed)
            digest = _input_digest(inputs)
            for policy_name, policy_type in POLICIES.items():
                drivers, orders = inputs.fresh_state()
                simulation = DeliverySimulation(
                    drivers, orders, travel, dispatch_interval_minutes, policy_type(),
                )
                simulation.run_until(config.duration_minutes)
                runs.append(BenchmarkRun(
                    scenario_name, seed, policy_name, digest, len(inputs.orders),
                    calculate_metrics(simulation),
                ))

    summary: dict[str, dict[str, dict[str, float | None]]] = {}
    metric_names = (
        "mean_order_to_pickup_minutes", "p95_order_to_pickup_minutes",
        "mean_order_to_delivery_minutes", "p95_order_to_delivery_minutes",
        "completed_orders", "unfinished_orders", "driver_utilization",
        "empty_travel_miles", "policy_runtime_ms",
    )
    for scenario_name in settings:
        summary[scenario_name] = {}
        for policy_name in POLICIES:
            matching = [run.metrics for run in runs
                        if run.scenario == scenario_name and run.policy == policy_name]
            summary[scenario_name][policy_name] = {
                metric_name: _mean_or_none([getattr(item, metric_name) for item in matching])
                for metric_name in metric_names
            }
    return BenchmarkReport(settings, seeds, speed_mph, dispatch_interval_minutes,
                           tuple(runs), summary)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare dispatch policies on shared inputs")
    parser.add_argument("--seeds", nargs="+", type=int, default=list(range(10)))
    parser.add_argument("--scenarios", nargs="+", choices=DEMAND_RATES_PER_HOUR,
                        default=list(DEMAND_RATES_PER_HOUR))
    args = parser.parse_args()
    settings = {name: ScenarioSettings(DEMAND_RATES_PER_HOUR[name])
                for name in args.scenarios}
    report = run_benchmark(settings, tuple(args.seeds))
    print(json.dumps(asdict(report), indent=2))


if __name__ == "__main__":
    main()
