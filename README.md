# DispatchLab

A deterministic, discrete-event delivery dispatch simulator. The first slice contains a Python event queue and simulation clock; drivers, orders, dispatch policies, and the live dashboard follow in later slices.

Event times are simulated minutes starting at zero. The engine jumps to the next event time without waiting in real time. Events with equal times run in scheduling order. A handler may schedule more events at the current or a future time, but cannot schedule them in the past.

## Development setup

Create a Python 3.11+ virtual environment, activate it, and install the package with its `dev` optional dependencies. Run the tests with `python -m pytest`.

For events at the same simulated time, lower event priority runs first; within a priority, scheduling order breaks ties. Delivery events have priority 0 and dispatch ticks have priority 1, so arrivals and drop-offs can affect that tick.

Driver and order models support assignment, pickup, and delivery transitions. `DeliverySimulation` runs drivers and a hand-authored order stream through a finite horizon. It dispatches every three simulated minutes, starting at minute zero. At each tick, the oldest pending orders (up to the number of available drivers) are eligible. `OldestOrderGreedy` gives each eligible order its nearest remaining driver. `CheapestPairGreedy` repeatedly takes the cheapest available pair from that same eligible set. `OptimalMatching` uses SciPy to minimize the total pickup time for that same dispatch snapshot. Coordinates are miles and the default Euclidean travel model uses a configurable effective speed of 15 mph. Generated arrivals and benchmarking follow in later slices.
