# DispatchLab

A deterministic, discrete-event delivery dispatch simulator. The first slice contains a Python event queue and simulation clock; drivers, orders, dispatch policies, and the live dashboard follow in later slices.

Event times are simulated minutes starting at zero. The engine jumps to the next event time without waiting in real time. Events with equal times run in scheduling order. A handler may schedule more events at the current or a future time, but cannot schedule them in the past.

## Development setup

Create a Python 3.11+ virtual environment, activate it, and install the package with its `dev` optional dependencies. Run the tests with `python -m pytest`.

For events at the same simulated time, lower event priority runs first; within a priority, scheduling order breaks ties. Delivery events have priority 0 and dispatch ticks have priority 1, so arrivals and drop-offs can affect that tick.

Driver and order models support assignment, pickup, and delivery transitions. `DeliverySimulation` runs drivers and a hand-authored order stream through a finite horizon. It dispatches every three simulated minutes, starting at minute zero. At each tick, the oldest pending orders (up to the number of available drivers) are eligible. `OldestOrderGreedy` gives each eligible order its nearest remaining driver. `CheapestPairGreedy` repeatedly takes the cheapest available pair from that same eligible set. `OptimalMatching` uses SciPy to minimize the total pickup time for that same dispatch snapshot. Coordinates are miles and the default Euclidean travel model uses a configurable effective speed of 15 mph. Generated arrivals and benchmarking follow in later slices.

`generate_scenario` uses a local seeded random generator to produce initial driver positions and Poisson order arrivals in a square city. The default scenario settings use 20 drivers, a 10 × 10 mile city, and an eight-hour horizon; low, medium, and high demand use 10, 20, and 40 average arrivals per hour. `ScenarioInput.fresh_state()` creates independent mutable drivers and orders for each policy run. Arrivals and dispatch ticks at the horizon are skipped; deliveries completed exactly at the horizon count.

`calculate_metrics` reports mean and nearest-rank P95 order-to-pickup and order-to-delivery times, completed and unfinished orders, driver utilization from assignment through delivery (clipped at the horizon), empty miles traveled to pickups, and wall-clock time spent inside policy calls. Time statistics with no observations and utilization with no driver-time are unavailable (`None`).

Run `python -m dispatchlab.benchmark` for the low, medium, and high scenarios across ten fixed seeds. The command prints JSON containing every run, its input SHA-256 digest, and a per-policy summary that averages run-level metrics across seeds. Use `--seeds` and `--scenarios` to select smaller experiments. Simulation outcomes reproduce for the same inputs; policy runtime is a wall-clock measurement and can vary.

The first measured comparison is in [benchmarks/initial_report.md](benchmarks/initial_report.md), with per-run data in [benchmarks/initial_results.json](benchmarks/initial_results.json).
