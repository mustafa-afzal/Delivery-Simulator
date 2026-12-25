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

## Session: 12/23 | Algorithm Implementation + Benchmarking

- What I implemented: 
    - Implemented 3 algorithms: greedy oldest order, greedy cheapest pair,
        and optimal matching
    - Also implemented methodology for benchmarking using seeds
- What I learned:
    - I learned that you can use seeds to reproduce the same output
        given the same seed, kind of like a hash function, and this
        allows us to create multiple mutable copies of data so algos 
        can receive similar starting conditions
    - I learned how the 3 algorithms work, what separates them, and 
        our hypothesis that optimal matching would be most efficient
        was correct based on our observable data.
- Technical decisions and why:
    - Constant-rate Poisson arrivals at 10, 20, and 40 orders per hour
        depending on demand levels, constant rate was easier to implement,
        can make it more realistic later on.
    - Run each scenario for 8 simulated hours, hard cutoff
    - Give all three policies fresh copies of same seeded inputs
    - 20 drivers, and 10 x 10 mile fixed city for now

- What I still don't understand: Review why optimal matching was faster,
    what could be the reason for that, it makes sense intuitively but
    read up on it more to figure out why, try to come up with a "proof"
    kind of thing
- Tests and results: 44 tests passed
- Next task: Implement 3D city overview first, then follow-driver camera