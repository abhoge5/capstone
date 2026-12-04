from app.models import OrderItem, OrderRequest
from app.repository import InMemoryOrderRepository
from app.service import OrderService


def sample_order() -> OrderRequest:
    return OrderRequest(
        customer_name="Anu",
        items=[
            OrderItem(name="Notebook", quantity=2, unit_price=50),
            OrderItem(name="Pen", quantity=1, unit_price=20),
        ],
    )


def test_calculate_total() -> None:
    service = OrderService(InMemoryOrderRepository())
    assert service.calculate_total(sample_order().items) == 120.0


def test_create_and_list_orders() -> None:
    service = OrderService(InMemoryOrderRepository())
    first_order = service.create_order(sample_order())
    second_order = service.create_order(sample_order())

    assert first_order.order_id == 1
    assert second_order.order_id == 2
    assert first_order.total == 120.0
    assert service.list_orders() == [first_order, second_order]