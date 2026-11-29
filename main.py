from decimal import Decimal
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from database import get_db
from models import Coffee, Order, OrderItem
from schemas import (
    Category, CoffeeCreate, CoffeeResponse, OrderCreate, OrderResponse, OrderStatusUpdate, OrderSummary,
)

app = FastAPI(title="Coffee Shop API", version="3.0.0")
DB = Annotated[Session, Depends(get_db)]
orders_with_items = select(Order).options(selectinload(Order.items)).order_by(Order.id)
allowed_transitions = {
    "Pending": {"Preparing", "Cancelled"},
    "Preparing": {"Completed", "Cancelled"},
    "Completed": set(),
    "Cancelled": set(),
}


def find_coffee(db: Session, coffee_id: int, *, lock=False):
    coffee = db.get(Coffee, coffee_id, with_for_update=lock)
    if coffee is None:
        raise HTTPException(404, "Coffee not found")
    return coffee


def find_order(db: Session, order_id: int, *, lock=False):
    stmt = orders_with_items.where(Order.id == order_id)
    order = db.scalar(stmt.with_for_update() if lock else stmt)
    if order is None:
        raise HTTPException(404, "Order not found")
    return order


@app.get("/")
def home():
    return {"message": "Welcome to Coffee Shop"}


@app.get("/coffees", response_model=list[CoffeeResponse])
def get_coffees(
    db: DB, category: Category | None = None, max_price: Decimal | None = Query(None, gt=0),
    limit: int | None = Query(None, ge=1), offset: int = Query(0, ge=0),
):
    stmt = select(Coffee).order_by(Coffee.id)
    if category is not None:
        stmt = stmt.where(Coffee.category == category)
    if max_price is not None:
        stmt = stmt.where(Coffee.price <= max_price)
    return db.scalars(stmt.limit(limit).offset(offset)).all()


@app.get("/coffees/count")
def count_coffees(db: DB):
    return {"total_coffees": db.scalar(select(func.count(Coffee.id)))}


@app.get("/coffees/search", response_model=list[CoffeeResponse])
def search_coffees(db: DB, name: str = Query(min_length=1)):
    stmt = select(Coffee).where(Coffee.name.icontains(name, autoescape=True)).order_by(Coffee.id)
    return db.scalars(stmt).all()


@app.get("/coffees/{coffee_id}", response_model=CoffeeResponse)
def get_coffee(coffee_id: int, db: DB):
    return find_coffee(db, coffee_id)


@app.post("/coffees", response_model=CoffeeResponse, status_code=201)
def create_coffee(data: CoffeeCreate, db: DB):
    with db.begin():
        coffee = Coffee(**data.model_dump())
        db.add(coffee)
    return coffee


@app.put("/coffees/{coffee_id}", response_model=CoffeeResponse)
def update_coffee(coffee_id: int, data: CoffeeCreate, db: DB):
    with db.begin():
        coffee = find_coffee(db, coffee_id, lock=True)
        values = data.model_dump()
        if "stock" not in data.model_fields_set:
            del values["stock"]
        for field, value in values.items():
            setattr(coffee, field, value)
    return coffee


@app.delete("/coffees/{coffee_id}")
def delete_coffee(coffee_id: int, db: DB):
    try:
        with db.begin():
            db.delete(find_coffee(db, coffee_id, lock=True))
    except IntegrityError as exc:
        raise HTTPException(409, "Coffee is used in an order") from exc
    return {"message": "Coffee deleted successfully"}


@app.post("/orders", response_model=OrderResponse, status_code=201)
def create_order(data: OrderCreate, db: DB):
    with db.begin():
        ids = sorted({item.coffee_id for item in data.items})
        stmt = select(Coffee).where(Coffee.id.in_(ids)).order_by(Coffee.id).with_for_update()
        menu = {coffee.id: coffee for coffee in db.scalars(stmt)}
        order = Order(customer_name=data.customer_name, total_price=Decimal("0.00"))
        for item in data.items:
            coffee = menu.get(item.coffee_id)
            if coffee is None:
                raise HTTPException(404, "Coffee not found")
            if not coffee.available:
                raise HTTPException(409, f"{coffee.name} is not available")
            if coffee.stock < item.quantity:
                raise HTTPException(409, f"Insufficient stock for {coffee.name}")
            coffee.stock -= item.quantity
            subtotal = coffee.price * item.quantity
            order.items.append(OrderItem(
                coffee_id=coffee.id, coffee_name=coffee.name, quantity=item.quantity,
                unit_price=coffee.price, subtotal=subtotal,
            ))
            order.total_price += subtotal
        db.add(order)
    return order


@app.get("/orders", response_model=list[OrderResponse])
def get_orders(db: DB):
    return db.scalars(orders_with_items).all()


@app.get("/orders/count")
def count_orders(db: DB):
    return {"total_orders": db.scalar(select(func.count(Order.id)))}


@app.get("/orders/summary", response_model=OrderSummary)
def order_summary(db: DB):
    count, total = db.execute(select(func.count(Order.id), func.sum(Order.total_price))).one()
    return OrderSummary(total_orders=count, total_order_value=total or Decimal("0.00"))


@app.get("/orders/revenue")
def order_revenue(db: DB):
    return {"total_revenue": format(order_summary(db).total_order_value, ".2f")}


@app.get("/orders/search", response_model=list[OrderResponse])
def search_orders(db: DB, customer_name: str = Query(min_length=1)):
    return db.scalars(orders_with_items.where(Order.customer_name.icontains(customer_name, autoescape=True))).all()


@app.get("/orders/{order_id}", response_model=OrderResponse)
def get_order(order_id: int, db: DB):
    return find_order(db, order_id)


@app.delete("/orders/{order_id}")
def delete_order(order_id: int, db: DB):
    with db.begin():
        db.delete(find_order(db, order_id, lock=True))
    return {"message": "Order deleted successfully"}


@app.patch("/orders/{order_id}/status", response_model=OrderResponse)
def update_order_status(order_id: int, update: OrderStatusUpdate, db: DB):
    with db.begin():
        order = find_order(db, order_id, lock=True)
        if update.status != order.status and update.status not in allowed_transitions[order.status]:
            raise HTTPException(409, f"Cannot change {order.status} to {update.status}")
        order.status = update.status
    return order
