# Live simulation protocol (v1)

The Python simulation determines assignments, pickup/drop-off times, and final metrics. The API prepares a deterministic run in memory; the WebSocket replays its timeline at a chosen wall-clock speed. Browser animation never changes simulation state.

## Connections

- `POST /api/runs`: JSON body with `scenario` (`low`, `medium`, `high`), `policy`, `seed`, `fleet_size`, `duration_minutes`, and `playback_speed`. Returns `run_id`, `event_count`, `duration_minutes`, `generated_orders`, and same-input `comparison` metrics for all three policies.
- `WS /api/runs/{run_id}/stream`: sends an initial state, ordered simulation events, and final metrics. A missing run ID closes with WebSocket code 1008.

Every message has `type`, `sim_time_minutes`, `sequence`, and `data`. The sequence breaks ties between messages at the same simulated time.

| Type | Data | Meaning |
|---|---|---|
| `run_started` | Initial driver IDs/positions, configuration, `arrival_rate_per_hour`, `travel_model` | Initialize the scene. |
| `order_arrived` | Order ID, pickup, drop-off | Add a pending order. |
| `dispatch` | Empty object | A dispatch tick was processed. |
| `driver_assigned` | Driver ID, order ID | Change both visible states. |
| `leg_started` | Driver/order IDs, phase, `from`, `to`, `waypoints`, `arrival_time_minutes` | Interpolate along connected road waypoints from this message's time to the scheduled arrival time. |
| `order_picked_up` | Driver ID, order ID | The engine reached pickup. |
| `order_delivered` | Driver/order IDs, final position | The engine completed delivery; release the driver. |
| `run_finished` | Final metrics | Stop the playback clock at the horizon. |

Coordinates are `[x, y]` in synthetic miles. Live positions lie on integer intersections of a 10 × 10 mile grid. Adjacent waypoints differ by one mile along one axis. The Python road model uses Dijkstra to choose the route, and both the engine's event times and the browser animation use that route. Buildings occupy the blocks between roads. The frontend offers a city overview and a follow-driver camera; camera movement and smoothed visual heading never change event times. At 240× speed, an eight-hour run lasts two real minutes. The backend uses `sim_time_minutes × 60 / playback_speed` to pace messages; event timestamps never change. Runs are currently stored in one API process and replay from the beginning on a new WebSocket connection. Pause/resume, persistence, and weighted roads are later work.
