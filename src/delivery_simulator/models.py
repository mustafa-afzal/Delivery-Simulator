"""Driver and order state for a single delivery simulation."""

from dataclasses import dataclass, field
from enum import Enum


@dataclass(frozen=True)
class Position:
    x: float
    y: float


class DriverStatus(str, Enum):
    AVAILABLE = "available"
    TRAVELING_TO_PICKUP = "traveling_to_pickup"
    DELIVERING = "delivering"


class OrderStatus(str, Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    PICKED_UP = "picked_up"
    DELIVERED = "delivered"


@dataclass
class Driver:
    id: int
    position: Position
    status: DriverStatus = field(default=DriverStatus.AVAILABLE, init=False)
    current_order_id: int | None = field(default=None, init=False)


@dataclass
class Order:
    id: int
    arrival_time: float
    pickup: Position
    dropoff: Position
    status: OrderStatus = field(default=OrderStatus.PENDING, init=False)
    assigned_driver_id: int | None = field(default=None, init=False)


def assign(driver: Driver, order: Order) -> None:
    """Assign a pending order to an available driver."""
    if driver.status is not DriverStatus.AVAILABLE or driver.current_order_id is not None:
        raise ValueError("driver is not available")
    if order.status is not OrderStatus.PENDING or order.assigned_driver_id is not None:
        raise ValueError("order is not pending")
    driver.status = DriverStatus.TRAVELING_TO_PICKUP
    driver.current_order_id = order.id
    order.status = OrderStatus.ASSIGNED
    order.assigned_driver_id = driver.id


def pickup(driver: Driver, order: Order) -> None:
    """Record that the assigned driver reached the order's pickup point."""
    if (driver.status is not DriverStatus.TRAVELING_TO_PICKUP
            or order.status is not OrderStatus.ASSIGNED
            or driver.current_order_id != order.id
            or order.assigned_driver_id != driver.id):
        raise ValueError("driver and order are not paired for pickup")
    driver.position = order.pickup
    driver.status = DriverStatus.DELIVERING
    order.status = OrderStatus.PICKED_UP


def deliver(driver: Driver, order: Order) -> None:
    """Finish the delivery and release the driver at the drop-off point."""
    if (driver.status is not DriverStatus.DELIVERING
            or order.status is not OrderStatus.PICKED_UP
            or driver.current_order_id != order.id
            or order.assigned_driver_id != driver.id):
        raise ValueError("driver and order are not paired for delivery")
    driver.position = order.dropoff
    driver.status = DriverStatus.AVAILABLE
    driver.current_order_id = None
    order.status = OrderStatus.DELIVERED
