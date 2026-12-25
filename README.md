# Food Delivery Simulator

A deterministic, discrete-event delivery dispatch simulator with three assignment policies, reproducible benchmarks, and a live 3D city dashboard.

Event times are simulated minutes starting at zero. The engine jumps to the next event time without waiting in real time. Events with equal times run in scheduling order. A handler may schedule more events at the current or a future time, but cannot schedule them in the past.

## Development setup

Create a Python 3.11+ virtual environment, activate it, and install the package with its `dev` optional dependencies. Run the tests with `python -m pytest`.

For events at the same simulated time, lower event priority runs first; within a priority, scheduling order breaks ties. Delivery events have priority 0 and dispatch ticks have priority 1, so arrivals and drop-offs can affect that tick.

Driver and order models support assignment, pickup, and delivery transitions. `DeliverySimulation` runs drivers and an order stream through a finite horizon. It dispatches every three simulated minutes, starting at minute zero. At each tick, the oldest pending orders (up to the number of available drivers) are eligible. `OldestOrderGreedy` gives each eligible order its nearest remaining driver. `CheapestPairGreedy` repeatedly takes the cheapest available pair from that same eligible set. `OptimalMatching` uses SciPy to minimize the total pickup time for that same dispatch snapshot. Coordinates are miles and the default Euclidean travel model uses a configurable effective speed of 15 mph.

`generate_scenario` uses a local seeded random generator to produce initial driver positions and Poisson order arrivals in a square city. The default scenario settings use 20 drivers, a 10 × 10 mile city, and an eight-hour horizon; low, medium, and high demand use 10, 20, and 40 average arrivals per hour. `ScenarioInput.fresh_state()` creates independent mutable drivers and orders for each policy run. Arrivals and dispatch ticks at the horizon are skipped; deliveries completed exactly at the horizon count.

`calculate_metrics` reports mean and nearest-rank P95 order-to-pickup and order-to-delivery times, completed and unfinished orders, driver utilization from assignment through delivery (clipped at the horizon), empty miles traveled to pickups, and wall-clock time spent inside policy calls. Time statistics with no observations and utilization with no driver-time are unavailable (`None`).

Run `python -m delivery_simulator.benchmark` for the low, medium, and high scenarios across ten fixed seeds. The command prints JSON containing every run, its input SHA-256 digest, and a per-policy summary that averages run-level metrics across seeds. Use `--seeds` and `--scenarios` to select smaller experiments. Simulation outcomes reproduce for the same inputs; policy runtime is a wall-clock measurement and can vary.

The first measured comparison is in [benchmarks/initial_report.md](benchmarks/initial_report.md), with per-run data in [benchmarks/initial_results.json](benchmarks/initial_results.json).

## Live 3D city

Start the API with `uvicorn delivery_simulator.api:app --reload` from the project root. In another terminal, install the frontend with `npm install` in `web/`, then start it with `npm run dev`. Run frontend camera checks with `npm test`. Open the local Vite URL. The default eight-hour run plays in about two minutes at 240× speed.

The API creates a seeded run at `POST /api/runs`. Its response also compares all three policies on fresh copies of the same generated road-grid scenario; the selected policy is streamed to the city view. `WS /api/runs/{run_id}/stream` sends `run_started`, timestamped engine events, and `run_finished` with final metrics. Live low, medium, and high demand average 3, 6, and 7 orders per hour with the default five-driver fleet. These are Poisson averages, so individual runs vary. Live runs place drivers and orders on a one-mile street grid. Dijkstra's algorithm finds connected road waypoints; the same route sets dispatch costs, travel time, and the car's visible path. Each `leg_started` event includes those waypoints and the scheduled arrival time. Pickup and delivery state changes come from the engine's events.

The city fills the browser viewport. **Configure run** and **Fleet snapshot** open panels over it; the activity log has been removed. The run configuration offers seeds 1–5 for easy replay. After playback finishes, Fleet snapshot shows bars for completed orders and average pickup wait across policies, plus stacked summaries of other metrics without horizontal scrolling. That is one seeded scenario, so use the separate multi-seed benchmark for broader conclusions. Choose **City overview** or **Follow driver** before or during a run. The compact **Driver to follow** picker starts in **Auto · moving driver** mode: it follows a moving car, switches when that car stops and another is moving, and waits on the current car if none are moving. Choose a numbered driver or click a car to keep following that specific driver. In follow mode, a brief yellow popup marks pickups and a green popup marks deliveries by the driver on screen; backend events determine their timing. The camera and car heading ease through turns while their positions remain on the road route. Road and vehicle widths are styled for legibility in 3D; they do not change simulated miles or travel time. Runs are held in API process memory, and playback controls beyond choosing speed before launch are future work.

The city view uses dark asphalt, short yellow center dashes between intersections, and repeatable building variations with doors, windows, roofs, and sidewalks. These visual details do not change the road graph or benchmark inputs.

The existing published benchmark still uses seeded continuous coordinates and Euclidean travel, so its results are a separate baseline from the single-scenario road-grid comparison in the live app.

The message contract is described in [docs/live-protocol.md](docs/live-protocol.md).
