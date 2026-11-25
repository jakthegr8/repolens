"""Orders, how their totals are computed, and where they are stored."""

import json
import sqlite3
from dataclasses import dataclass, field

from pydantic import BaseModel

TAX_RATE = 0.08
DISCOUNTS = {"WELCOME10": 0.10, "LOYAL20": 0.20}


class LineItem(BaseModel):
    sku: str
    quantity: int
    unit_price_cents: int


@dataclass
class Order:
    id: int
    user_id: int
    items: list[LineItem] = field(default_factory=list)
    discount_code: str | None = None

    def subtotal_cents(self) -> int:
        return sum(item.quantity * item.unit_price_cents for item in self.items)

    def total_cents(self) -> int:
        """Apply the discount first, then tax on the discounted amount, rounded to the cent."""
        discount = DISCOUNTS.get(self.discount_code or "", 0.0)
        discounted = self.subtotal_cents() * (1 - discount)
        return round(discounted * (1 + TAX_RATE))

    def summary(self) -> dict[str, object]:
        return {"id": self.id, "items": len(self.items), "total_cents": self.total_cents()}


class OrderRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def get(self, order_id: int) -> Order | None:
        row = self.connection.execute(
            "SELECT id, user_id, items, discount_code FROM orders WHERE id = ?", (order_id,)
        ).fetchone()
        return self._order(row) if row else None

    def list_for_user(self, user_id: int) -> list[Order]:
        rows = self.connection.execute(
            "SELECT id, user_id, items, discount_code FROM orders WHERE user_id = ? ORDER BY id", (user_id,)
        ).fetchall()
        return [self._order(row) for row in rows]

    def add(self, order: Order) -> Order:
        items = json.dumps([item.model_dump() for item in order.items])
        cursor = self.connection.execute(
            "INSERT INTO orders (user_id, items, discount_code) VALUES (?, ?, ?)",
            (order.user_id, items, order.discount_code),
        )
        self.connection.commit()
        order.id = int(cursor.lastrowid or 0)
        return order

    @staticmethod
    def _order(row: tuple[int, int, str, str | None]) -> Order:
        order_id, user_id, items, discount_code = row
        return Order(order_id, user_id, [LineItem(**item) for item in json.loads(items)], discount_code)
