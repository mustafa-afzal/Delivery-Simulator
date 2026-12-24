"""A small headless simulation of one driver's timed deliveries."""

from dataclasses import dataclass, field
import math

from .events import Event, Simulation
from .models import Driver, DriverStatus, Order, OrderStatus, assign, deliver, pickup
from .travel import EuclideanTravelTime, TravelTime


@dataclass
class DeliverySimulation:
    driver: Driver
    incoming_orders: list[Order]
    travel: TravelTime = field(default_factory=EuclideanTravelTime)
    dispatch_interval: float = 3.0
    clock: Simulation = field(default_factory=Simulation, init=False)
    orders: dict[int, Order] = field(default_factory=dict, init=False)
    history: list[tuple[float, str, int | None]] = field(default_factory=list, init=False)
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
        for order in self.incoming_orders:
            if not math.isfinite(order.arrival_time) or order.arrival_time < 0:
                raise ValueError("arrival time must be finite and nonnegative")
            if order.status is not OrderStatus.PENDING:
                raise ValueError("incoming orders must be pending")
            if order.arrival_time <= end_time:
                self.clock.schedule(order.arrival_time, "arrival", order)
        tick = 0
        while tick * self.dispatch_interval <= end_time:
            self.clock.schedule(tick * self.dispatch_interval, "dispatch", priority=1)
            tick += 1
        self._started = True
        self.clock.run_until(end_time, self._handle)

    def _handle(self, clock: Simulation, event: Event) -> None:
        if event.kind == "arrival":
            order = event.payload
            assert isinstance(order, Order)
            self.orders[order.id] = order
            self.history.append((clock.time, "arrival", order.id))
        elif event.kind == "dispatch":
            self.history.append((clock.time, "dispatch", None))
            if self.driver.status is DriverStatus.AVAILABLE:
                waiting = [order for order in self.orders.values() if order.status is OrderStatus.PENDING]
                if waiting:
                    order = min(waiting, key=lambda item: (item.arrival_time, item.id))
                    minutes = self.travel.minutes(self.driver.position, order.pickup)
                    assign(self.driver, order)
                    self.history.append((clock.time, "assigned", order.id))
                    clock.schedule(clock.time + minutes, "pickup", order.id)
        elif event.kind == "pickup":
            order = self.orders[event.payload]
            pickup(self.driver, order)
            self.history.append((clock.time, "pickup", order.id))
            minutes = self.travel.minutes(order.pickup, order.dropoff)
            clock.schedule(clock.time + minutes, "dropoff", order.id)
        elif event.kind == "dropoff":
            order = self.orders[event.payload]
            deliver(self.driver, order)
            self.history.append((clock.time, "dropoff", order.id))
        else:
            raise ValueError(f"unknown event kind: {event.kind}")
