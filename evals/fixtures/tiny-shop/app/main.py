"""Tiny Shop's HTTP routes."""

from fastapi import Depends, FastAPI, HTTPException

from app.auth import issue_token, require_user, verify_password
from app.db import connect, find_user
from app.orders import LineItem, Order, OrderRepository

app = FastAPI(title="Tiny Shop")
connection = connect()
orders = OrderRepository(connection)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/login")
def login(username: str, password: str) -> dict[str, str]:
    user = find_user(connection, username)
    if user is None or not verify_password(password, user.salt, user.password_hash):
        raise HTTPException(status_code=401, detail="invalid credentials")
    return {"token": issue_token(user.id)}


@app.get("/orders")
def list_orders(user_id: int = Depends(require_user)) -> list[dict[str, object]]:
    return [order.summary() for order in orders.list_for_user(user_id)]


@app.get("/orders/{order_id}")
def get_order(order_id: int, user_id: int = Depends(require_user)) -> dict[str, object]:
    order = orders.get(order_id)
    if order is None or order.user_id != user_id:
        raise HTTPException(status_code=404, detail="order not found")
    return order.summary()


@app.post("/orders", status_code=201)
def create_order(
    items: list[LineItem], discount_code: str | None = None, user_id: int = Depends(require_user)
) -> dict[str, object]:
    return orders.add(Order(id=0, user_id=user_id, items=items, discount_code=discount_code)).summary()
