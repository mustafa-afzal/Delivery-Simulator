# DispatchLab

A deterministic, discrete-event delivery dispatch simulator. The first slice contains a Python event queue and simulation clock; drivers, orders, dispatch policies, and the live dashboard follow in later slices.

Event times are simulated minutes starting at zero. The engine jumps to the next event time without waiting in real time. Events with equal times run in scheduling order. A handler may schedule more events at the current or a future time, but cannot schedule them in the past.

## Development setup

Create a Python 3.11+ virtual environment, activate it, and install the package with its `dev` optional dependencies. Run the tests with `python -m pytest`.

The current event queue does not give arrival events special priority over dispatch events. That rule will be added when dispatch behavior is implemented.

Driver and order models now support assignment, pickup, and delivery transitions. These transitions are currently called directly; timed delivery events and travel calculations are the next slice.
