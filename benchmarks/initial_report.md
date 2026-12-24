# Initial dispatch comparison

This report summarizes [the raw benchmark runs](initial_results.json). It is a synthetic Euclidean-city experiment, not a measurement of real delivery operations.

## Configuration

- Policies: oldest-order-first greedy, cheapest-pair-first greedy, optimal snapshot matching.
- Ten paired seeds: 0 through 9. Each policy receives fresh state from the same generated input for each scenario and seed; matching SHA-256 digests are recorded in the raw JSON.
- Twenty drivers; 10 × 10 mile square city; 15 mph effective speed; three-minute dispatch interval; eight-hour hard cutoff.
- Constant-rate Poisson arrivals averaging 10, 20, or 40 orders per hour for low, medium, or high demand.
- Each table value is the arithmetic mean of the ten run-level values. P95 values are calculated within each run, then averaged across runs. Runtime is wall-clock time spent inside policy calls across one simulated run.

## Measured results

| Demand | Policy | Mean pickup wait (min) | Mean P95 pickup wait (min) | Mean completed | Mean unfinished | Mean empty miles | Mean policy runtime (ms) |
|---|---|---:|---:|---:|---:|---:|---:|
| Low | Oldest-order greedy | 7.86 | 16.89 | 73.3 | 3.8 | 122.7 | 0.333 |
| Low | Cheapest-pair greedy | 7.92 | 16.95 | 73.1 | 4.0 | 124.1 | 0.375 |
| Low | Optimal matching | 7.84 | 16.57 | 73.1 | 4.0 | 122.5 | 0.563 |
| Medium | Oldest-order greedy | 9.53 | 20.87 | 144.3 | 10.0 | 309.7 | 0.467 |
| Medium | Cheapest-pair greedy | 9.51 | 20.89 | 144.2 | 10.1 | 310.6 | 0.530 |
| Medium | Optimal matching | 9.37 | 20.67 | 144.4 | 9.9 | 304.6 | 0.750 |
| High | Oldest-order greedy | 58.68 | 110.24 | 223.8 | 85.0 | 1038.4 | 0.272 |
| High | Cheapest-pair greedy | 56.62 | 106.83 | 226.6 | 82.2 | 1027.8 | 0.333 |
| High | Optimal matching | 56.18 | 106.10 | 227.2 | 81.6 | 1012.3 | 0.500 |

In these ten seeds, optimal matching had the lowest mean pickup wait and empty travel in medium and high demand. Under high demand, the mean completed count was 227.2 for optimal matching and 223.8 for oldest-order greedy. Low-demand differences were small. These observations do not establish statistical significance or performance on real streets.

Policy runtime is particularly sensitive to system load and the number and size of dispatch calls. Repeated measurements are needed before drawing a runtime conclusion. The simulator currently uses uniform locations, constant-rate arrivals, fixed speed, and no road network, traffic, driver repositioning, or rush-hour pattern.
