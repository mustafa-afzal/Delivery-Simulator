# Road Grid dispatch comparison

20 paired seeds: 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19. Effective speed: 15 mph; dispatch interval: 3 simulated minutes.
Each policy receives a fresh copy of the same generated drivers and orders for a scenario and seed. Results are synthetic, not measurements of real deliveries.

## Scenarios

| Demand | Fleet | Avg orders/hour | City (mi) | Horizon (min) |
| --- | ---: | ---: | ---: | ---: |
| low | 5 | 3 | 10 × 10 | 480 |
| medium | 5 | 6 | 10 × 10 | 480 |
| high | 5 | 7 | 10 × 10 | 480 |

## Mean per-run outcomes

| Demand | Policy | Pickup wait (min) | P95 pickup (min) | Completed | Unfinished | Empty miles | Policy runtime (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| low | oldest_order_greedy | 22.22 | 47.82 | 21.60 | 2.25 | 117.90 | 2.944 |
| low | cheapest_pair_greedy | 22.13 | 47.84 | 21.60 | 2.25 | 118.00 | 3.135 |
| low | optimal_matching | 22.11 | 47.71 | 21.55 | 2.30 | 117.60 | 3.000 |
| medium | oldest_order_greedy | 54.37 | 102.02 | 35.95 | 11.00 | 262.00 | 4.380 |
| medium | cheapest_pair_greedy | 53.61 | 101.80 | 36.05 | 10.90 | 261.70 | 4.158 |
| medium | optimal_matching | 52.69 | 99.63 | 35.90 | 11.05 | 257.30 | 4.242 |
| high | oldest_order_greedy | 72.01 | 130.98 | 37.35 | 17.70 | 279.50 | 4.231 |
| high | cheapest_pair_greedy | 72.22 | 130.68 | 37.50 | 17.55 | 276.35 | 4.174 |
| high | optimal_matching | 71.54 | 129.47 | 37.70 | 17.35 | 275.30 | 4.433 |

## Paired mean differences vs oldest-order greedy

Each difference is policy minus oldest-order greedy on the **same seed**. Negative pickup wait or empty miles is lower; positive completed orders is higher.

| Demand | Policy | Pickup pairs | Lower/tied/higher wait | Δ pickup wait (min) | Δ P95 pickup (min) | Δ completed | Δ empty miles |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| low | cheapest_pair_greedy | 20/20 | 2/18/0 | -0.09 | +0.03 | +0.00 | +0.10 |
| low | optimal_matching | 20/20 | 2/18/0 | -0.11 | -0.10 | -0.05 | -0.30 |
| medium | cheapest_pair_greedy | 20/20 | 8/8/4 | -0.76 | -0.22 | +0.10 | -0.30 |
| medium | optimal_matching | 20/20 | 10/7/3 | -1.68 | -2.40 | -0.05 | -4.70 |
| high | cheapest_pair_greedy | 20/20 | 8/9/3 | +0.21 | -0.30 | +0.15 | -3.15 |
| high | optimal_matching | 20/20 | 8/9/3 | -0.47 | -1.52 | +0.35 | -4.20 |

Time metrics exclude runs without that observation. Policy runtime is a wall-clock measurement and varies with system load. These results do not establish statistical significance or performance on real streets.
