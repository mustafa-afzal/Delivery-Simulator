# Review handoff: live simulation, road routing, and follow camera

## Scope

- `src/delivery_simulator/travel.py` uses Dijkstra on a one-mile grid to calculate live routes and travel times; the benchmark can now use either that road-grid model or the Euclidean baseline.
- `src/delivery_simulator/delivery.py` emits ordered presentation events from engine state transitions, including travel-leg waypoints and scheduled arrival times.
- `src/delivery_simulator/api.py` creates seeded runs and replays the timeline over a paced WebSocket; it does not decide simulation outcomes.
- Run creation now replays all three policies against one generated road-grid input with fresh model state per policy. The response includes comparison metrics; only the selected policy is streamed.
- Live demand presets are 3/6/7 average orders per hour for the default five-driver fleet. The published Euclidean benchmark still uses 10/20/40 with 20 drivers.
- `web/` contains the React/TypeScript city overview, selectable follow-driver camera, vehicle animation, scenario controls, and live/final statistics.
- `web/src/cityLayout.ts` generates repeatable building shapes and street dashes. The 3D scene renders varied facades, doors, windows, roofs, sidewalks, and instanced yellow road markings without changing travel costs.
- `web/src/followMilestones.ts` filters pickup/delivery stream events to the currently followed driver. `App.tsx` shows short event popups and clears them when switching to city overview or starting another run.
- `web/src/App.tsx` now fills the viewport with the city. Configure run and Fleet snapshot are dialogs, the driver picker is a compact app menu, seeds are selected from 1–5, and the activity feed is gone. The fleet dialog shows a three-policy comparison after playback finishes.
- Pickup milestones are yellow and delivery milestones stay green. Final results use visible value tiles; three-policy detail summaries stack vertically without a horizontal table.
- The project folder is `Delivery-Simulator`, the Python import is `delivery_simulator`, and the browser title and header say Food Delivery Simulator. The previous D mark and favicon were removed.
- `benchmark.py` can replay 20 paired seeds on the live road-grid settings, records per-seed differences against oldest-order greedy, and generates the measured JSON and Markdown artifacts under `benchmarks/`.
- `docs/live-protocol.md` defines the JSON messages.

## Checks performed

- Python tests: 57 passed, including road-grid benchmark replay, same-input digests, paired deltas, and the no-pickup case.
- Frontend tests: 8 passed, covering camera smoothing, automatic driver switching, deterministic building variation, road dash placement, and popup event filtering.
- Frontend TypeScript and production build: passed.
- Browser: started a medium-demand, seed-42 optimal run at 480×, selected a moving driver, entered follow mode, returned to city overview, and changed the followed driver after the run finished. The browser reported no errors. Screenshots showed a low camera behind the selected car and the full-city overview after switching back.
- City visuals: checked the updated overview and a live follow-driver run in a separate browser session; black streets, yellow dashes, varied facades, and windows were visible with no browser errors.
- Usability check: both camera modes are selectable before a run, the driver picker defaults to Auto, and the full buttons fit at desktop and narrow widths. Verified in the browser.
- Popup behavior is covered by frontend event-filter tests and the production build; the new popup has not yet had a live browser visual check.
- Full-screen panel layout passed TypeScript and the production build. Browser control was unavailable during this change, so the new layout still needs a visual interaction check.
- Pickup color and fleet layout changes passed all 8 frontend tests and a production build; browser control remained unavailable for the visual check.
- After the rename, 54 Python tests, 8 frontend tests, the production build, and the benchmark CLI passed. The restarted local API and frontend each returned HTTP 200.
- The road-grid CLI produced 180 measured runs and 120 paired deltas over 20 seeds × 3 demand levels × 3 policies. A second run reproduced every input digest, simulated outcome, and paired delta after excluding wall-clock policy runtime. README links resolve.

## Review focus

- Verify each `leg_started.arrival_time_minutes` agrees with the engine's pickup/drop-off event and that same-time event sequence remains deterministic.
- Check WebSocket pacing against simulated timestamps, and behavior on disconnect or a stale run ID.
- Check browser interpolation follows each axis-aligned waypoint segment, including zero-distance legs, late frames, and the hard cutoff.
- Check camera and car-heading smoothing at tight turns and when selecting a different driver. The camera must not affect engine event times or route positions.
- Check that Auto keeps a moving driver, switches when that driver becomes idle and another is moving, and holds position when no driver is moving. The wider road meshes and smaller building footprints are visual only.
- Check that dash markers stop short of intersections, building footprints stay clear of streets, and the additional facade meshes remain responsive during playback.
- Check that follow popups appear only for the driver currently on screen and only from engine pickup/delivery events. Confirm they clear on a new run or return to overview.
- Confirm the 3/6/7 hourly demand presets appear in the run configuration and stream. Medium demand with seed 1 now produces different optimal pickup wait and empty travel results; other seeds may still tie.
- Review `run_benchmark` with `travel_model="road_grid"`: each policy gets fresh drivers, orders, and a fresh route cache for each seed. Check paired deltas are policy minus oldest-order greedy and that missing pickup times remain unavailable.
- Check dialog opening, closing, and focus in a browser, including at a narrow viewport. Check the driver menu stays compact and closes on Escape or outside click. Confirm the policy comparison appears only after playback finishes and that a restart clears prior results.
- Run storage is in one process's memory. Pause/resume, weighted road networks, and deployment are later work.

## CI and hosting preparation

- Added push/PR GitHub Actions jobs for Python 3.11 tests and Node 22 frontend tests/build.
- Added a free Render Blueprint, Python version selection, and configurable
  deployed browser origins for the API. Added a deployment guide for Vercel's
  `web/` Vite project and the Render service.
- Review the CORS origin parsing, Render start/health settings, and the fact
  that a green CI build does not prove the live WebSocket works across hosts.
- Publishing remains pending until the reviewed files are committed and pushed
  by Mustafa; neither GitHub Actions nor a live deployment has run yet.
