from fastapi.testclient import TestClient

from dispatchlab.api import app
from dispatchlab import (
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
    assert first["data"]["arrival_rate_per_hour"] == 6
    expected = generate_scenario(
        ScenarioSettings(6, fleet_size=5, duration_minutes=60, location_mode="road_grid"),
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
