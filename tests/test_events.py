import pytest

from delivery_simulator import Event, Simulation


def test_events_run_in_time_then_insertion_order() -> None:
    simulation = Simulation()
    observed = []
    simulation.schedule(5, "dispatch")
    simulation.schedule(50 / 60, "arrival", "first")
    simulation.schedule(5, "arrival", "second")
    simulation.schedule(50 / 60, "note")

    simulation.run(lambda sim, event: observed.append((sim.time, event.kind, event.payload)))

    assert observed == [
        (50 / 60, "arrival", "first"),
        (50 / 60, "note", None),
        (5, "dispatch", None),
        (5, "arrival", "second"),
    ]
    assert simulation.time == 5


def test_empty_run_keeps_clock_at_zero() -> None:
    simulation = Simulation()
    simulation.run(lambda sim, event: pytest.fail("unexpected event"))
    assert simulation.time == 0


def test_priority_breaks_same_time_ties_before_insertion_order() -> None:
    simulation = Simulation()
    seen = []
    simulation.schedule(3, "dispatch", priority=1)
    simulation.schedule(3, "arrival")
    simulation.schedule(3, "dropoff")
    simulation.run(lambda sim, event: seen.append(event.kind))
    assert seen == ["arrival", "dropoff", "dispatch"]


def test_handler_can_schedule_future_event_and_clock_never_moves_backward() -> None:
    simulation = Simulation()
    seen = []
    simulation.schedule(2, "first")

    def handle(sim: Simulation, event: Event) -> None:
        seen.append(sim.time)
        if sim.time == 2:
            sim.schedule(3, "second")
            with pytest.raises(ValueError, match="past"):
                sim.schedule(1, "invalid")

    simulation.run(handle)
    assert seen == [2, 3]


@pytest.mark.parametrize("time", [-1, float("inf"), float("nan")])
def test_invalid_event_time_is_rejected(time: float) -> None:
    with pytest.raises(ValueError, match="finite and nonnegative"):
        Simulation().schedule(time, "invalid")
