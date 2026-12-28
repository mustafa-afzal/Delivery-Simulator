# Food Delivery Simulator

A delivery dispatch simulator that compares three driver–order assignment policies under the same generated demand. A deterministic Python engine produces the outcomes; a FastAPI WebSocket replays them in a 3D React city.

## What it does

- Generates drivers, pickup/drop-off locations, and random order arrivals from a reproducible seed.
- Dispatches available drivers to the oldest eligible orders every three simulated minutes.
- Compares **oldest-order greedy**, **cheapest-pair greedy**, and **minimum-cost matching** using pickup travel time as the assignment cost.
- Shows cars following a synthetic road grid in a city overview or follow-driver view. Pickup and delivery notifications come from engine events.
- Reports pickup/delivery times, completed and unfinished orders, driver utilization, empty travel, and dispatch-policy runtime.

The browser offers a single-seed comparison after each run. The command-line benchmark runs multiple seeds and demand levels for a more useful comparison. Neither result models real-world traffic or delivery operations.

## Architecture

```mermaid
flowchart LR
    S[Seeded scenario generator] --> E[Discrete-event simulation]
    P[Assignment policies] --> E
    T[Travel-time model] --> E
    E --> B[Multi-seed benchmark]
    E --> A[FastAPI: prepared run + WebSocket]
    A --> U[React + TypeScript 3D city]
```

| Layer | Responsibility |
| --- | --- |
| `src/delivery_simulator/` | Owns the event queue, driver/order states, assignment policies, routing, and metrics. It runs without a server or browser. |
| `src/delivery_simulator/api.py` | Prepares a run and replays the engine's event timeline over a paced WebSocket. It does not decide assignments or event times. |
| `web/` | Renders the city with React, TypeScript, and React Three Fiber. It interpolates cars between backend timestamps; animation never changes simulation state. |
| `src/delivery_simulator/benchmark.py` | Replays identical generated inputs across policies and records per-run metrics and input digests. |

### How one run works

1. A local seeded random generator creates starting drivers and a Poisson stream of orders. Each order has an arrival time, pickup point, and drop-off point.
2. A priority queue processes events by **time, priority, then insertion sequence**. The simulation clock jumps directly to the next event; it does not wait in real time. Arrivals, pickups, and drop-offs at a dispatch time are processed before that dispatch tick.
3. At each three-minute tick, the engine takes the oldest pending orders, up to the number of available drivers. Every policy receives that same eligible set and returns one-to-one driver–order pairs.
4. Assignment schedules travel to pickup; pickup schedules travel to drop-off. A driver handles at most one order at a time. Orders move from pending → assigned → picked up → delivered; drivers move from available → to pickup → to drop-off → available.
5. The run stops at a fixed eight-hour simulated horizon. Work still in progress remains unfinished. Metrics use only events reached by that cutoff.
6. The API replays the selected policy's events at the chosen playback speed. At 240×, eight simulated hours take about two real minutes. The frontend uses route waypoints and scheduled arrival times to draw movement between events.

The live city uses a 10 × 10 mile grid with one-mile road segments. Dijkstra's algorithm finds connected routes for assignment costs, travel time, and animation. The benchmark supports both this road-grid model and a continuous-coordinate Euclidean baseline at an effective 15 mph. The `TravelTime` interface keeps routing replaceable.

### Assignment policies

| Policy | Decision at one dispatch tick |
| --- | --- |
| Oldest-order greedy | For each eligible order in arrival order, choose its nearest remaining driver. |
| Cheapest-pair greedy | Repeatedly take the cheapest remaining driver–order pair. |
| Optimal matching | Build the full pickup-time cost matrix and use SciPy's `linear_sum_assignment` to minimize its total cost. |

“Optimal” refers to **that dispatch snapshot**, not the entire future run. A lower assignment cost can still lead to different later availability, pickup waits, or completed-order counts. When only one order is eligible, all three policies can make the same choice.

### Fair comparisons

For each scenario and seed, the benchmark generates one immutable input stream, then gives each policy a fresh mutable copy of the same drivers and orders. Fleet size, travel model, dispatch interval, and cutoff stay fixed. The live comparison follows the same rule on the road grid; only the chosen policy is animated.

The live presets and road-grid benchmark use **5 drivers** and average **3 / 6 / 7 orders per hour** for low / medium / high demand. The Euclidean baseline uses **20 drivers** and **10 / 20 / 40 orders per hour**. These are separate experiments. Poisson arrivals vary from run to run, but repeating a seed recreates the same inputs. Policy runtime is measured with a wall clock and can vary even when simulation outcomes match.

See the [20-seed road-grid report](benchmarks/road_grid_report.md) and its [per-run data](benchmarks/road_grid_results.json), alongside the earlier [Euclidean baseline](benchmarks/initial_report.md). The [WebSocket protocol](docs/live-protocol.md) describes the live messages.

## Run locally

Requires Python 3.11+ and Node.js/npm. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
uvicorn delivery_simulator.api:app --reload
```

In another terminal:

```bash
cd web
npm ci
npm run dev
```

Open the Vite URL shown in the terminal (normally `http://localhost:5173`). Use **Configure run** to choose demand, policy, seed, fleet size, and playback speed. **Fleet snapshot** shows live counts and, after playback, the three-policy comparison.

To run the multi-seed benchmark from the repository root:

```bash
python -m delivery_simulator.benchmark --seeds 1 2 3 4 5
```

To reproduce the road-grid report with the live demand presets:

```bash
python -m delivery_simulator.benchmark --travel-model road_grid --seed-count 20 \
  --json-out benchmarks/road_grid_results.json \
  --markdown-out benchmarks/road_grid_report.md
```

The report records per-seed differences against oldest-order greedy. Negative pickup-wait differences mean a policy had a shorter wait on the same generated orders. Wall-clock policy runtime will change between reruns.

To check the project:

```bash
python -m pytest
cd web
npm test
npm run build
```

## CI and deployment

GitHub Actions runs the Python tests, frontend tests, and Vite production build
on pushes and pull requests. The live app can be hosted with Vercel for the
frontend and a free Render Python web service for the FastAPI/WebSocket backend.
See the [deployment guide](docs/deployment.md) for the service settings, browser
origin configuration, and live smoke test.

## What I learned

- **Deterministic event processing:** A timestamp alone is not enough to define same-time behavior. Priority and insertion sequence make event order explicit, and rejecting past events keeps the clock monotonic.
- **Fair experiments:** A seed reproduces random inputs; fresh copies keep one policy's state changes from leaking into another policy's run. Pairing results by seed controls for differences in generated orders. Equal inputs do not guarantee different outcomes.
- **Greedy versus optimal matching:** Choosing the cheapest pair immediately can prevent a lower-cost total assignment. Minimum-cost matching considers the full cost matrix, but only for the current dispatch tick.
- **Routing versus assignment:** Dijkstra finds a path between two locations; bipartite matching chooses which driver serves which order. They solve different parts of the system.
- **Simulation time versus playback time:** The Python engine owns pickup and delivery timestamps. The WebSocket controls when viewers see those events, while the frontend interpolates positions without changing the result.
- **System boundaries and testing:** Keeping the engine independent makes it possible to test lifecycle rules and hand-calculated routes without starting FastAPI or the 3D client. Multi-seed benchmarks and the live demo answer different questions.
- **Engineering workflow:** I practiced building bounded features on branches, running focused tests, and preparing changes for independent review.

## Current limits

The city is synthetic, roads are equally weighted, speed is fixed, and arrival rates are constant within a run. The API stores prepared runs in one process's memory; there is no persistence or pause/resume yet. A single live seed is a demonstration, not evidence that one policy always wins. The 20-seed report is descriptive and does not establish statistical significance. The next useful extensions are weighted road travel, changing demand over time, and experiments with different fleet sizes.
