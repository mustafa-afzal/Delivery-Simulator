"""A deterministic event queue and simulation clock.

Time is measured in simulated minutes. No wall-clock waiting occurs.
"""

from dataclasses import dataclass, field
import heapq
import math
from typing import Callable


@dataclass(frozen=True)
class Event:
    """One scheduled occurrence; sequence records when it was scheduled."""

    time: float
    sequence: int
    kind: str
    payload: object = None


@dataclass
class EventQueue:
    _heap: list[tuple[float, int, Event]] = field(default_factory=list)
    _next_sequence: int = 0

    def schedule(self, time: float, kind: str, payload: object = None) -> Event:
        if not math.isfinite(time) or time < 0:
            raise ValueError("event time must be finite and nonnegative")
        event = Event(time, self._next_sequence, kind, payload)
        self._next_sequence += 1
        heapq.heappush(self._heap, (event.time, event.sequence, event))
        return event

    def pop(self) -> Event:
        return heapq.heappop(self._heap)[2]

    def __bool__(self) -> bool:
        return bool(self._heap)


@dataclass
class Simulation:
    """Advances to each event and lets a handler apply its effects."""

    time: float = field(default=0.0, init=False)
    events: EventQueue = field(default_factory=EventQueue, init=False)

    def schedule(self, time: float, kind: str, payload: object = None) -> Event:
        if not math.isfinite(time) or time < 0:
            raise ValueError("event time must be finite and nonnegative")
        if time < self.time:
            raise ValueError("cannot schedule an event in the past")
        return self.events.schedule(time, kind, payload)

    def run(self, handle: Callable[["Simulation", Event], None]) -> None:
        while self.events:
            event = self.events.pop()
            self.time = event.time
            handle(self, event)
