"""HTTP run creation and timestamped WebSocket playback."""

import asyncio
from dataclasses import asdict, dataclass
import os
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .benchmark import POLICIES
from .delivery import DeliverySimulation
from .metrics import calculate_metrics
from .scenarios import LIVE_DEMAND_RATES_PER_HOUR, ScenarioSettings, generate_scenario
from .travel import GridRoadTravelTime


PolicyName = Literal["oldest_order_greedy", "cheapest_pair_greedy", "optimal_matching"]
ScenarioName = Literal["low", "medium", "high"]


class RunRequest(BaseModel):
    scenario: ScenarioName = "medium"
    policy: PolicyName = "optimal_matching"
    seed: int = 42
    fleet_size: int = Field(default=5, ge=1, le=100)
    duration_minutes: float = Field(default=480, gt=0, le=480)
    playback_speed: float = Field(default=240, ge=1, le=100_000)


@dataclass(frozen=True)
class PreparedRun:
    request: RunRequest
    drivers: list[dict[str, object]]
    timeline: list[dict[str, object]]
    metrics: dict[str, object]


def allowed_browser_origins() -> list[str]:
    """Allow the local Vite app and configured deployed frontend origins."""
    local = ["http://localhost:5173", "http://127.0.0.1:5173"]
    deployed = (origin.strip() for origin in
                os.getenv("DELIVERY_SIMULATOR_ALLOWED_ORIGINS", "").split(","))
    return local + [origin for origin in deployed if origin]


app = FastAPI(title="Food Delivery Simulator API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_browser_origins(),
    allow_methods=["POST", "GET"],
    allow_headers=["*"],
)
_runs: dict[str, PreparedRun] = {}


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/runs")
def create_run(request: RunRequest) -> dict[str, object]:
    settings = ScenarioSettings(
        arrival_rate_per_hour=LIVE_DEMAND_RATES_PER_HOUR[request.scenario],
        fleet_size=request.fleet_size,
        duration_minutes=request.duration_minutes,
        location_mode="road_grid",
    )
    inputs = generate_scenario(settings, request.seed)
    comparison: dict[str, dict[str, object]] = {}
    selected_timeline: list[dict[str, object]] = []
    selected_metrics: dict[str, object] = {}
    for policy_name, policy_type in POLICIES.items():
        drivers, orders = inputs.fresh_state()
        simulation = DeliverySimulation(
            drivers, orders, GridRoadTravelTime(), 3.0, policy_type(),
        )
        simulation.run_until(request.duration_minutes)
        policy_metrics = asdict(calculate_metrics(simulation))
        comparison[policy_name] = policy_metrics
        if policy_name == request.policy:
            selected_timeline = simulation.timeline
            selected_metrics = policy_metrics
    run_id = str(uuid4())
    _runs[run_id] = PreparedRun(
        request=request,
        drivers=[{"id": item.id, "position": [item.position.x, item.position.y]}
                 for item in inputs.drivers],
        timeline=selected_timeline,
        metrics=selected_metrics,
    )
    return {"run_id": run_id, "event_count": len(selected_timeline),
            "duration_minutes": request.duration_minutes,
            "generated_orders": len(inputs.orders), "comparison": comparison}


@app.websocket("/api/runs/{run_id}/stream")
async def stream_run(websocket: WebSocket, run_id: str) -> None:
    run = _runs.get(run_id)
    if run is None:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    await websocket.send_json({
        "type": "run_started", "sim_time_minutes": 0, "sequence": -1,
        "data": {
            "drivers": run.drivers,
            "city_size_miles": 10,
            "scenario": run.request.scenario,
            "arrival_rate_per_hour": LIVE_DEMAND_RATES_PER_HOUR[run.request.scenario],
            "policy": run.request.policy,
            "seed": run.request.seed,
            "duration_minutes": run.request.duration_minutes,
            "playback_speed": run.request.playback_speed,
            "travel_model": "road_grid",
        },
    })
    loop = asyncio.get_running_loop()
    real_start = loop.time()
    try:
        for event in run.timeline:
            target = float(event["sim_time_minutes"]) * 60 / run.request.playback_speed
            await asyncio.sleep(max(0, real_start + target - loop.time()))
            await websocket.send_json(event)
        target = run.request.duration_minutes * 60 / run.request.playback_speed
        await asyncio.sleep(max(0, real_start + target - loop.time()))
        await websocket.send_json({
            "type": "run_finished", "sim_time_minutes": run.request.duration_minutes,
            "sequence": len(run.timeline), "data": {"metrics": run.metrics},
        })
        await websocket.close()
    except WebSocketDisconnect:
        pass
