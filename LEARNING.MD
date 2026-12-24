## Session: 12/22 | Project Setup

- What I implemented: Initialized a python package, simulation clock starting at 0,
    an event record with time, sequence, kind, and payload, and a queue that processes
    events by time and then scheduling order. The engine jumps to each event's time
    and rejects events scheduled in the past
- What I learned: Just worked with Codex to make decisions about the project
- Technical decisions and why: 
    - Store each event's time, sequence, kind and payload; because the engine needs to know when something happened, what happened, and what data it needs.
    - Order priority queue by time, sequence
    - Architecture: Frontend (React and TypeScript), Backend(FastAPI),
        Simulation Engine (separate so we can run simulations without 
        running an application in terminal)
 
- What I still don't understand: 
    - Still need to better understand the algos we are implementing and project logistics
- Tests and results: Passed 6 te
- Next task: