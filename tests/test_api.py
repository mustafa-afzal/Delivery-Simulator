from fastapi.testclient import TestClient

from delivery_simulator.api import app, allowed_browser_origins, LIVE_DEMAND_RATES_PER_HOUR
from delivery_simulator.benchmark import POLICIES
from delivery_simulator.metrics import calculate_metrics
from delivery_simulator.travel import GridRoadTravelTime
from dataclasses import asdict
from delivery_simulator import (
    DeliverySimulation, Driver, EuclideanTravelTime, Order, Position,
    ScenarioSettings, generate_scenario,
)


def test_timeline_leg_matches_engine_pickup_time() -> None:
    simulation = DeliverySimulation(
        [Driver(1, Position(0, 0))],
        [Order(10, 1, Position(3, 4), Position(6, 8))],
        EuclideanTravelTime(60),
    )
    simulation.run_until(15)

    legs = [event for event in simulation.timeline if event["type"] == "leg_started"]
    pickups = [event for event in simulation.timeline if event["type"] == "order_picked_up"]
    deliveries = [event for event in simulation.timeline if event["type"] == "order_delivered"]

    assert legs[0]["sim_time_minutes"] == 3
    assert legs[0]["data"] == {
        "driver_id": 1, "order_id": 10, "phase": "to_pickup",
        "from": [0, 0], "to": [3, 4], "waypoints": [[0, 0], [3, 4]],
        "arrival_time_minutes": 8,
    }
    assert pickups[0]["sim_time_minutes"] == legs[0]["data"]["arrival_time_minutes"]
    assert legs[1]["data"]["arrival_time_minutes"] == deliveries[0]["sim_time_minutes"]
    assert [event["sequence"] for event in simulation.timeline] == list(range(len(simulation.timeline)))


def test_deployed_browser_origins_are_added_without_losing_local_development(monkeypatch) -> None:
    monkeypatch.setenv("DELIVERY_SIMULATOR_ALLOWED_ORIGINS",
                       " https://demo.vercel.app, https://preview.vercel.app, ")
    assert allowed_browser_origins() == [
        "http://localhost:5173", "http://127.0.0.1:5173",
        "https://demo.vercel.app", "https://preview.vercel.app",
    ]


def test_local_origin_preflight_allowed_but_unlisted_origin_blocked() -> None:
    client = TestClient(app)
    headers = {"Origin": "http://localhost:5173",
               "Access-Control-Request-Method": "POST"}
    response = client.options("/api/runs", headers=headers)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == headers["Origin"]

    response = client.options("/api/runs", headers={**headers, "Origin": "https://other.example"})
    assert response.status_code == 400


def test_http_run_and_websocket_stream() -> None:
    client = TestClient(app)
    response = client.post("/api/runs", json={
        "scenario": "low", "policy": "optimal_matching", "seed": 42,
        "fleet_size": 2, "duration_minutes": 0.1, "playback_speed": 100_000,
    })
    assert response.status_code == 200
    run = response.json()

    messages = []
    with client.websocket_connect(f"/api/runs/{run['run_id']}/stream") as websocket:
        while True:
            message = websocket.receive_json()
            messages.append(message)
            if message["type"] == "run_finished":
                break

    assert messages[0]["type"] == "run_started"
    assert messages[0]["data"]["travel_model"] == "road_grid"
    assert len(messages[0]["data"]["drivers"]) == 2
    assert messages[-1]["type"] == "run_finished"
    assert len(messages) == run["event_count"] + 2
    assert [message["sequence"] for message in messages] == list(range(-1, len(messages) - 1))
    assert all(left["sim_time_minutes"] <= right["sim_time_minutes"]
               for left, right in zip(messages, messages[1:]))


def test_run_request_rejects_invalid_policy_and_duration() -> None:
    client = TestClient(app)
    assert client.post("/api/runs", json={"policy": "unknown"}).status_code == 422
    assert client.post("/api/runs", json={"duration_minutes": 0}).status_code == 422


def test_live_run_streams_road_aligned_legs() -> None:
    client = TestClient(app)
    response = client.post("/api/runs", json={
        "scenario": "high", "seed": 42, "fleet_size": 5,
        "duration_minutes": 60, "playback_speed": 100_000,
    })
    assert response.status_code == 200
    legs = []
    arrivals = 0
    with client.websocket_connect(f"/api/runs/{response.json()['run_id']}/stream") as websocket:
        first = websocket.receive_json()
        while True:
            event = websocket.receive_json()
            if event["type"] == "leg_started":
                legs.append(event)
            if event["type"] == "order_arrived":
                arrivals += 1
            if event["type"] == "run_finished":
                break

    assert first["data"]["travel_model"] == "road_grid"
    assert first["data"]["arrival_rate_per_hour"] == 7
    expected = generate_scenario(
        ScenarioSettings(7, fleet_size=5, duration_minutes=60, location_mode="road_grid"),
        seed=42,
    )
    assert arrivals == len(expected.orders)
    assert all(all(float(value).is_integer() for value in driver["position"])
               for driver in first["data"]["drivers"])
    assert legs
    for leg in legs:
        data = leg["data"]
        points = data["waypoints"]
        assert points[0] == data["from"]
        assert points[-1] == data["to"]
        assert all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1
                   for a, b in zip(points, points[1:]))


def test_live_comparison_replays_identical_road_inputs_for_each_policy() -> None:
    client = TestClient(app)
    request = {"scenario": "high", "seed": 1, "fleet_size": 3,
               "duration_minutes": 60, "playback_speed": 100_000,
               "policy": "cheapest_pair_greedy"}
    response = client.post("/api/runs", json=request)
    assert response.status_code == 200
    payload = response.json()
    inputs = generate_scenario(ScenarioSettings(
        LIVE_DEMAND_RATES_PER_HOUR["high"], fleet_size=3,
        duration_minutes=60, location_mode="road_grid"), seed=1)
    assert payload["generated_orders"] == len(inputs.orders)
    assert set(payload["comparison"]) == set(POLICIES)

    for name, policy_type in POLICIES.items():
        drivers, orders = inputs.fresh_state()
        simulation = DeliverySimulation(
            drivers, orders, GridRoadTravelTime(), 3.0, policy_type())
        simulation.run_until(60)
        expected = asdict(calculate_metrics(simulation))
        for metric in ("completed_orders", "unfinished_orders",
                       "mean_order_to_pickup_minutes", "empty_travel_miles"):
            assert payload["comparison"][name][metric] == expected[metric]

    with client.websocket_connect(f"/api/runs/{payload['run_id']}/stream") as websocket:
        while True:
            message = websocket.receive_json()
            if message["type"] == "run_finished":
                break
    assert message["data"]["metrics"] == payload["comparison"][request["policy"]]


def test_default_live_demand_exposes_a_policy_difference_for_seed_one() -> None:
    response = TestClient(app).post("/api/runs", json={"scenario": "medium", "seed": 1})
    assert response.status_code == 200
    comparison = response.json()["comparison"]
    assert (comparison["oldest_order_greedy"]["mean_order_to_pickup_minutes"]
            != comparison["optimal_matching"]["mean_order_to_pickup_minutes"])
