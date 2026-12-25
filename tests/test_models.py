import pytest

from delivery_simulator import (
    Driver, DriverStatus, Order, OrderStatus, Position, assign, deliver, pickup,
)


def make_pair() -> tuple[Driver, Order]:
    return (
        Driver(1, Position(0, 0)),
        Order(10, 0, Position(2, 3), Position(5, 8)),
    )


def test_full_lifecycle_moves_driver_to_dropoff() -> None:
    driver, order = make_pair()
    assign(driver, order)
    assert (driver.status, driver.current_order_id) == (DriverStatus.TRAVELING_TO_PICKUP, order.id)
    assert (order.status, order.assigned_driver_id) == (OrderStatus.ASSIGNED, driver.id)
    pickup(driver, order)
    assert (driver.status, order.status, driver.position) == (
        DriverStatus.DELIVERING, OrderStatus.PICKED_UP, order.pickup,
    )
    deliver(driver, order)
    assert (driver.status, driver.current_order_id, driver.position) == (
        DriverStatus.AVAILABLE, None, order.dropoff,
    )
    assert (order.status, order.assigned_driver_id) == (OrderStatus.DELIVERED, driver.id)


def test_busy_driver_cannot_take_second_order_and_second_order_stays_pending() -> None:
    driver, first = make_pair()
    second = Order(11, 1, Position(1, 1), Position(4, 4))
    assign(driver, first)
    with pytest.raises(ValueError, match="driver is not available"):
        assign(driver, second)
    assert (second.status, second.assigned_driver_id) == (OrderStatus.PENDING, None)
    assert driver.current_order_id == first.id


def test_order_cannot_be_assigned_twice() -> None:
    driver, order = make_pair()
    another_driver = Driver(2, Position(9, 9))
    assign(driver, order)
    with pytest.raises(ValueError, match="order is not pending"):
        assign(another_driver, order)
    assert (another_driver.status, another_driver.current_order_id) == (DriverStatus.AVAILABLE, None)


def test_invalid_or_wrong_driver_transitions_leave_state_unchanged() -> None:
    driver, order = make_pair()
    other = Driver(2, Position(9, 9))
    with pytest.raises(ValueError, match="pickup"):
        pickup(driver, order)
    with pytest.raises(ValueError, match="delivery"):
        deliver(driver, order)
    assign(driver, order)
    with pytest.raises(ValueError, match="pickup"):
        pickup(other, order)
    with pytest.raises(ValueError, match="delivery"):
        deliver(driver, order)
    assert (driver.status, order.status, driver.position) == (
        DriverStatus.TRAVELING_TO_PICKUP, OrderStatus.ASSIGNED, Position(0, 0),
    )
