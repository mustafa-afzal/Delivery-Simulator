# Review handoff: live simulation, road routing, and follow camera

## Scope

- `src/dispatchlab/travel.py` uses Dijkstra on a one-mile grid to calculate live routes and travel times; the Euclidean model remains the benchmark baseline.
- `src/dispatchlab/delivery.py` emits ordered presentation events from engine state transitions, including travel-leg waypoints and scheduled arrival times.
- `src/dispatchlab/api.py` creates seeded runs and replays the timeline over a paced WebSocket; it does not decide simulation outcomes.
- Live demand presets are 2/3/6 average orders per hour for the default five-driver fleet. The published Euclidean benchmark still uses 10/20/40 with 20 drivers.
- `web/` contains the React/TypeScript city overview, selectable follow-driver camera, vehicle animation, scenario controls, event feed, and live/final statistics.
- `web/src/cityLayout.ts` generates repeatable building shapes and street dashes. The 3D scene renders varied facades, doors, windows, roofs, sidewalks, and instanced yellow road markings without changing travel costs.
- `docs/live-protocol.md` defines the JSON messages.

## Checks performed

- Python tests: 52 passed, including the hand-calculated 3-mile road route, engine timing, and HTTP/WebSocket waypoint contract tests.
- Frontend tests: 6 passed, covering camera smoothing, automatic driver switching, deterministic building variation, and road dash placement.
- Frontend TypeScript and production build: passed.
- Browser: started a medium-demand, seed-42 optimal run at 480×, selected a moving driver, entered follow mode, returned to city overview, and changed the followed driver after the run finished. The browser reported no errors. Screenshots showed a low camera behind the selected car and the full-city overview after switching back.
- City visuals: checked the updated overview and a live follow-driver run in a separate browser session; black streets, yellow dashes, varied facades, and windows were visible with no browser errors.
- Usability check: both camera modes are selectable before a run, the driver picker defaults to Auto, and the full buttons fit at desktop and narrow widths. Verified in the browser.

## Review focus

- Verify each `leg_started.arrival_time_minutes` agrees with the engine's pickup/drop-off event and that same-time event sequence remains deterministic.
- Check WebSocket pacing against simulated timestamps, and behavior on disconnect or a stale run ID.
- Check browser interpolation follows each axis-aligned waypoint segment, including zero-distance legs, late frames, and the hard cutoff.
- Check camera and car-heading smoothing at tight turns and when selecting a different driver. The camera must not affect engine event times or route positions.
- Check that Auto keeps a moving driver, switches when that driver becomes idle and another is moving, and holds position when no driver is moving. The wider road meshes and smaller building footprints are visual only.
- Check that dash markers stop short of intersections, building footprints stay clear of streets, and the additional facade meshes remain responsive during playback.
- Run storage is in one process's memory. Pause/resume, weighted road networks, and deployment are later work.
