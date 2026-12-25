"""A headless simulation of timed deliveries."""

from dataclasses import dataclass, field
import math
from time import perf_counter_ns

from .events import Event, Simulation
from .models import Driver, DriverStatus, Order, OrderStatus, assign, deliver, pickup
from .policies import DispatchPolicy, DriverCandidate, OldestOrderGreedy, OrderCandidate
from .travel import EuclideanTravelTime, TravelTime


@dataclass
class DeliverySimulation:
    drivers: list[Driver]
    incoming_orders: list[Order]
    travel: TravelTime = field(default_factory=EuclideanTravelTime)
    dispatch_interval: float = 3.0
    policy: DispatchPolicy = field(default_factory=OldestOrderGreedy)
    clock: Simulation = field(default_factory=Simulation, init=False)
    orders: dict[int, Order] = field(default_factory=dict, init=False)
    history: list[tuple[float, str, int | None]] = field(default_factory=list, init=False)
    timeline: list[dict[str, object]] = field(default_factory=list, init=False)
    assignment_history: list[tuple[float, int, int]] = field(default_factory=list, init=False)
    pickup_times: dict[int, float] = field(default_factory=dict, init=False)
    dropoff_times: dict[int, float] = field(default_factory=dict, init=False)
    empty_travel_miles: float = field(default=0.0, init=False)
    policy_runtime_ns: int = field(default=0, init=False)
    policy_calls: int = field(default=0, init=False)
    horizon_minutes: float | None = field(default=None, init=False)
    _started: bool = field(default=False, init=False)

    def run_until(self, end_time: float) -> None:
        if self._started:
            raise ValueError("this delivery simulation has already run")
        if not math.isfinite(end_time) or end_time < 0:
            raise ValueError("end time must be finite and nonnegative")
        if not math.isfinite(self.dispatch_interval) or self.dispatch_interval <= 0:
            raise ValueError("dispatch interval must be finite and positive")
        if len({order.id for order in self.incoming_orders}) != len(self.incoming_orders):
            raise ValueError("order IDs must be unique")
        if len({driver.id for driver in self.drivers}) != len(self.drivers):
            raise ValueError("driver IDs must be unique")
        for order in self.incoming_orders:
            if not math.isfinite(order.arrival_time) or order.arrival_time < 0:
                raise ValueError("arrival time must be finite and nonnegative")
            if order.status is not OrderStatus.PENDING:
                raise ValueError("incoming orders must be pending")
            if order.arrival_time < end_time:
                self.clock.schedule(order.arrival_time, "arrival", order)
        tick = 0
        while tick * self.dispatch_interval < end_time:
            self.clock.schedule(tick * self.dispatch_interval, "dispatch", priority=1)
            tick += 1
        self._started = True
        self.clock.run_until(end_time, self._handle)
        self.horizon_minutes = end_time

    def _record(self, time: float, kind: str, data: dict[str, object]) -> None:
        self.timeline.append({
            "type": kind,
            "sim_time_minutes": time,
            "sequence": len(self.timeline),
            "data": data,
        })

    def _handle(self, clock: Simulation, event: Event) -> None:
        if event.kind == "arrival":
            order = event.payload
            assert isinstance(order, Order)
            self.orders[order.id] = order
            self.history.append((clock.time, "arrival", order.id))
            self._record(clock.time, "order_arrived", {
                "order_id": order.id,
                "pickup": [order.pickup.x, order.pickup.y],
                "dropoff": [order.dropoff.x, order.dropoff.y],
            })
        elif event.kind == "dispatch":
            self.history.append((clock.time, "dispatch", None))
            self._record(clock.time, "dispatch", {})
            available = sorted(
                (driver for driver in self.drivers if driver.status is DriverStatus.AVAILABLE),
                key=lambda driver: driver.id,
            )
            waiting = sorted(
                (order for order in self.orders.values() if order.status is OrderStatus.PENDING),
                key=lambda order: (order.arrival_time, order.id),
            )[:len(available)]
            if available and waiting:
                drivers_by_id = {driver.id: driver for driver in available}
                orders_by_id = {order.id: order for order in waiting}
                driver_candidates = [DriverCandidate(driver.id, driver.position)
                                     for driver in available]
                order_candidates = [OrderCandidate(order.id, order.arrival_time, order.pickup)
                                    for order in waiting]
                start_ns = perf_counter_ns()
                pairs = self.policy.assignments(driver_candidates, order_candidates, self.travel)
                self.policy_runtime_ns += perf_counter_ns() - start_ns
                self.policy_calls += 1
                if (len(pairs) != len(waiting)
                        or len({driver_id for driver_id, _ in pairs}) != len(pairs)
                        or len({order_id for _, order_id in pairs}) != len(pairs)
                        or any(driver_id not in drivers_by_id or order_id not in orders_by_id
                               for driver_id, order_id in pairs)):
                    raise ValueError("policy returned invalid assignments")
                for driver_id, order_id in pairs:
                    driver = drivers_by_id[driver_id]
                    order = orders_by_id[order_id]
                    route = self.travel.route(driver.position, order.pickup)
                    minutes = route.duration_minutes
                    empty_miles = route.distance_miles
                    assign(driver, order)
                    self.empty_travel_miles += empty_miles
                    self.history.append((clock.time, "assigned", order.id))
                    self.assignment_history.append((clock.time, driver.id, order.id))
                    self._record(clock.time, "driver_assigned", {
                        "driver_id": driver.id, "order_id": order.id,
                    })
                    self._record(clock.time, "leg_started", {
                        "driver_id": driver.id, "order_id": order.id,
                        "phase": "to_pickup",
                        "from": [driver.position.x, driver.position.y],
                        "to": [order.pickup.x, order.pickup.y],
                        "waypoints": [[point.x, point.y] for point in route.waypoints],
                        "arrival_time_minutes": clock.time + minutes,
                    })
                    clock.schedule(clock.time + minutes, "pickup", (driver.id, order.id))
        elif event.kind == "pickup":
            driver_id, order_id = event.payload
            driver = next(driver for driver in self.drivers if driver.id == driver_id)
            order = self.orders[order_id]
            pickup(driver, order)
            self.pickup_times[order.id] = clock.time
            self.history.append((clock.time, "pickup", order.id))
            self._record(clock.time, "order_picked_up", {
                "driver_id": driver.id, "order_id": order.id,
            })
            route = self.travel.route(order.pickup, order.dropoff)
            minutes = route.duration_minutes
            self._record(clock.time, "leg_started", {
                "driver_id": driver.id, "order_id": order.id,
                "phase": "to_dropoff",
                "from": [order.pickup.x, order.pickup.y],
                "to": [order.dropoff.x, order.dropoff.y],
                "waypoints": [[point.x, point.y] for point in route.waypoints],
                "arrival_time_minutes": clock.time + minutes,
            })
            clock.schedule(clock.time + minutes, "dropoff", (driver.id, order.id))
        elif event.kind == "dropoff":
            driver_id, order_id = event.payload
            driver = next(driver for driver in self.drivers if driver.id == driver_id)
            order = self.orders[order_id]
            deliver(driver, order)
            self.dropoff_times[order.id] = clock.time
            self.history.append((clock.time, "dropoff", order.id))
            self._record(clock.time, "order_delivered", {
                "driver_id": driver.id, "order_id": order.id,
                "position": [driver.position.x, driver.position.y],
            })
        else:
            raise ValueError(f"unknown event kind: {event.kind}")
