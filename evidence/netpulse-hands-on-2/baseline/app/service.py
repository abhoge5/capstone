from typing import List

from app.models import OrderItem, OrderRequest, OrderResponse
from app.repository import OrderRepository


class OrderService:
    def __init__(self, repository: OrderRepository) -> None:
        self.repository = repository

    def calculate_total(self, items: List[OrderItem]) -> float:
        return round(sum(item.quantity * item.unit_price for item in items), 2)

    def create_order(self, request: OrderRequest) -> OrderResponse:
        total = self.calculate_total(request.items)
        order = OrderResponse(
            order_id=0,
            customer_name=request.customer_name,
            items=request.items,
            total=total,
        )
        return self.repository.save(order)

    def list_orders(self) -> List[OrderResponse]:
        return self.repository.list_all()