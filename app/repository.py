from typing import List, Protocol

from app.models import OrderResponse


class OrderRepository(Protocol):
    def save(self, order: OrderResponse) -> OrderResponse:
        ...

    def list_all(self) -> List[OrderResponse]:
        ...


class InMemoryOrderRepository:
    def __init__(self) -> None:
        self._orders: List[OrderResponse] = []

    def save(self, order: OrderResponse) -> OrderResponse:
        order.order_id = len(self._orders) + 1
        self._orders.append(order)
        return order

    def list_all(self) -> List[OrderResponse]:
        return list(self._orders)