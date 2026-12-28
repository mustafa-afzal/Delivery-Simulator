"""Replay identical synthetic inputs across dispatch policies."""

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
from statistics import mean
from typing import Literal

from .delivery import DeliverySimulation
from .metrics import SimulationMetrics, calculate_metrics
from .policies import CheapestPairGreedy, OldestOrderGreedy, OptimalMatching
from .scenarios import (
    DEMAND_RATES_PER_HOUR, LIVE_DEMAND_RATES_PER_HOUR,
    ScenarioInput, ScenarioSettings, generate_scenario,
)
from .travel import EuclideanTravelTime, GridRoadTravelTime


POLICIES = {
    "oldest_order_greedy": OldestOrderGreedy,
    "cheapest_pair_greedy": CheapestPairGreedy,
    "optimal_matching": OptimalMatching,
}
TravelModel = Literal["euclidean", "road_grid"]
BASELINE_POLICY = "oldest_order_greedy"


@dataclass(frozen=True)
class BenchmarkRun:
    scenario: str
    seed: int
    policy: str
    input_sha256: str
    generated_orders: int
    metrics: SimulationMetrics


@dataclass(frozen=True)
class PairedDelta:
    """Policy minus oldest-order greedy on the same generated input."""

    scenario: str
    seed: int
    policy: str
    mean_order_to_pickup_minutes: float | None
    p95_order_to_pickup_minutes: float | None
    completed_orders: int
    empty_travel_miles: float


@dataclass(frozen=True)
class BenchmarkReport:
    settings: dict[str, ScenarioSettings]
    seeds: tuple[int, ...]
    speed_mph: float
    dispatch_interval_minutes: float
    runs: tuple[BenchmarkRun, ...]
    summary: dict[str, dict[str, dict[str, float | None]]]
    travel_model: TravelModel
    paired_deltas: tuple[PairedDelta, ...]


def _input_digest(inputs: ScenarioInput) -> str:
    data = json.dumps(asdict(inputs), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _mean_or_none(values: list[float | None]) -> float | None:
    observed = [value for value in values if value is not None]
    return mean(observed) if observed else None


def _delta(value: float | None, baseline: float | None) -> float | None:
    return value - baseline if value is not None and baseline is not None else None


def run_benchmark(
    settings: dict[str, ScenarioSettings],
    seeds: tuple[int, ...],
    speed_mph: float = 15.0,
    dispatch_interval_minutes: float = 3.0,
    travel_model: TravelModel = "euclidean",
) -> BenchmarkReport:
    if not settings or not seeds:
        raise ValueError("benchmark needs scenarios and seeds")
    if travel_model not in ("euclidean", "road_grid"):
        raise ValueError("unknown travel model")
    if travel_model == "road_grid" and any(
        config.location_mode != "road_grid" for config in settings.values()
    ):
        raise ValueError("road-grid benchmark needs road-grid scenario locations")
    runs = []
    paired_deltas = []
    for scenario_name, config in settings.items():
        for seed in seeds:
            inputs = generate_scenario(config, seed)
            digest = _input_digest(inputs)
            seed_metrics: dict[str, SimulationMetrics] = {}
            for policy_name, policy_type in POLICIES.items():
                drivers, orders = inputs.fresh_state()
                travel = (GridRoadTravelTime(int(config.city_size_miles), speed_mph)
                          if travel_model == "road_grid" else EuclideanTravelTime(speed_mph))
                simulation = DeliverySimulation(
                    drivers, orders, travel, dispatch_interval_minutes, policy_type(),
                )
                simulation.run_until(config.duration_minutes)
                metrics = calculate_metrics(simulation)
                seed_metrics[policy_name] = metrics
                runs.append(BenchmarkRun(
                    scenario_name, seed, policy_name, digest, len(inputs.orders),
                    metrics,
                ))
            baseline = seed_metrics[BASELINE_POLICY]
            for policy_name, metrics in seed_metrics.items():
                if policy_name == BASELINE_POLICY:
                    continue
                paired_deltas.append(PairedDelta(
                    scenario_name, seed, policy_name,
                    _delta(metrics.mean_order_to_pickup_minutes,
                           baseline.mean_order_to_pickup_minutes),
                    _delta(metrics.p95_order_to_pickup_minutes,
                           baseline.p95_order_to_pickup_minutes),
                    metrics.completed_orders - baseline.completed_orders,
                    metrics.empty_travel_miles - baseline.empty_travel_miles,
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
                           tuple(runs), summary, travel_model, tuple(paired_deltas))


def _number(value: float | None, digits: int = 2, signed: bool = False) -> str:
    if value is None:
        return "—"
    return f"{value:+.{digits}f}" if signed else f"{value:.{digits}f}"


def render_markdown(report: BenchmarkReport) -> str:
    """Format measured runs without making a winner or significance claim."""
    lines = [
        f"# {report.travel_model.replace('_', ' ').title()} dispatch comparison",
        "",
        f"{len(report.seeds)} paired seeds: {', '.join(map(str, report.seeds))}. "
        f"Effective speed: {report.speed_mph:g} mph; "
        f"dispatch interval: {report.dispatch_interval_minutes:g} simulated minutes.",
        "Each policy receives a fresh copy of the same generated drivers and orders "
        "for a scenario and seed. Results are synthetic, not measurements of real deliveries.",
        "",
        "## Scenarios",
        "",
        "| Demand | Fleet | Avg orders/hour | City (mi) | Horizon (min) |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, config in report.settings.items():
        lines.append(f"| {name} | {config.fleet_size} | {config.arrival_rate_per_hour:g} "
                     f"| {config.city_size_miles:g} × {config.city_size_miles:g} "
                     f"| {config.duration_minutes:g} |")
    lines.extend([
        "",
        "## Mean per-run outcomes",
        "",
        "| Demand | Policy | Pickup wait (min) | P95 pickup (min) | Completed | "
        "Unfinished | Empty miles | Policy runtime (ms) |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for scenario_name in report.settings:
        for policy_name in POLICIES:
            values = report.summary[scenario_name][policy_name]
            lines.append(
                f"| {scenario_name} | {policy_name} "
                f"| {_number(values['mean_order_to_pickup_minutes'])} "
                f"| {_number(values['p95_order_to_pickup_minutes'])} "
                f"| {_number(values['completed_orders'])} "
                f"| {_number(values['unfinished_orders'])} "
                f"| {_number(values['empty_travel_miles'])} "
                f"| {_number(values['policy_runtime_ms'], 3)} |"
            )
    lines.extend([
        "",
        "## Paired mean differences vs oldest-order greedy",
        "",
        "Each difference is policy minus oldest-order greedy on the **same seed**. "
        "Negative pickup wait or empty miles is lower; positive completed orders is higher.",
        "",
        "| Demand | Policy | Pickup pairs | Lower/tied/higher wait | Δ pickup wait (min) | Δ P95 pickup (min) "
        "| Δ completed | Δ empty miles |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for scenario_name in report.settings:
        for policy_name in POLICIES:
            if policy_name == BASELINE_POLICY:
                continue
            matching = [delta for delta in report.paired_deltas
                        if delta.scenario == scenario_name and delta.policy == policy_name]
            pickup_values = [delta.mean_order_to_pickup_minutes for delta in matching
                             if delta.mean_order_to_pickup_minutes is not None]
            lower = sum(value < -1e-9 for value in pickup_values)
            higher = sum(value > 1e-9 for value in pickup_values)
            tied = len(pickup_values) - lower - higher
            lines.append(
                f"| {scenario_name} | {policy_name} | {len(pickup_values)}/{len(matching)} "
                f"| {lower}/{tied}/{higher} "
                f"| {_number(_mean_or_none([d.mean_order_to_pickup_minutes for d in matching]), signed=True)} "
                f"| {_number(_mean_or_none([d.p95_order_to_pickup_minutes for d in matching]), signed=True)} "
                f"| {_number(mean(d.completed_orders for d in matching), signed=True)} "
                f"| {_number(mean(d.empty_travel_miles for d in matching), signed=True)} |"
            )
    lines.extend([
        "",
        "Time metrics exclude runs without that observation. Policy runtime is a wall-clock "
        "measurement and varies with system load. These results do not establish "
        "statistical significance or performance on real streets.",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare dispatch policies on shared inputs")
    parser.add_argument("--travel-model", choices=("euclidean", "road_grid"),
                        default="euclidean")
    parser.add_argument("--seeds", nargs="+", type=int)
    parser.add_argument("--seed-count", type=int, default=10)
    parser.add_argument("--scenarios", nargs="+", choices=DEMAND_RATES_PER_HOUR,
                        default=list(DEMAND_RATES_PER_HOUR))
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--markdown-out", type=Path)
    args = parser.parse_args()
    if args.seed_count < 1:
        parser.error("--seed-count must be positive")
    rates = (LIVE_DEMAND_RATES_PER_HOUR if args.travel_model == "road_grid"
             else DEMAND_RATES_PER_HOUR)
    settings = {name: ScenarioSettings(
        rates[name], fleet_size=5 if args.travel_model == "road_grid" else 20,
        location_mode="road_grid" if args.travel_model == "road_grid" else "uniform",
    ) for name in args.scenarios}
    report = run_benchmark(settings, tuple(args.seeds if args.seeds is not None
                                            else range(args.seed_count)),
                           travel_model=args.travel_model)
    if args.json_out:
        args.json_out.write_text(json.dumps(asdict(report), indent=2) + "\n")
        print(f"Wrote {args.json_out}")
    if args.markdown_out:
        args.markdown_out.write_text(render_markdown(report))
        print(f"Wrote {args.markdown_out}")
    if not args.json_out and not args.markdown_out:
        print(json.dumps(asdict(report), indent=2))


if __name__ == "__main__":
    main()
