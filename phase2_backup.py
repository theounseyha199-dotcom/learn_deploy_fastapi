from decimal import Decimal, ROUND_HALF_UP
from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

app = FastAPI(title="Coffee Shop API")


# ==========================
# 1. Schema
# ==========================

class CoffeeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=50)
    price: float = Field(gt=0)
    category: Literal["Hot", "Cold"]
    available: bool = True


class CoffeeResponse(CoffeeCreate):
    id: int


# ==========================
# 2. Temporary Database
# ==========================

coffees = [
    {
        "id": 1,
        "name": "Espresso",
        "price": 1.50,
        "category": "Hot",
        "available": True
    },
    {
        "id": 2,
        "name": "Iced Latte",
        "price": 2.50,
        "category": "Cold",
        "available": True
    },
    {
        "id": 3,
        "name": "Cappuccino",
        "price": 3.00,
        "category": "Hot",
        "available": True
    }
]

next_id = 4


# ==========================
# 3. Home API
# ==========================

@app.get("/")
def home():
    return {"message": "Welcome to Coffee Shop"}


# ==========================
# 4. Get All & Filter
# ==========================

@app.get("/coffees", response_model=list[CoffeeResponse])
def get_coffees(
    category: Literal["Hot", "Cold"] | None = None,
    max_price: float | None = Query(default=None, gt=0)
):
    result = []

    for coffee in coffees:
        if category is not None and coffee["category"] != category:
            continue

        if max_price is not None and coffee["price"] > max_price:
            continue

        result.append(coffee)

    return result


# ==========================
# 5. Helper Function
# ==========================

def find_coffee(coffee_id: int):
    for coffee in coffees:
        if coffee["id"] == coffee_id:
            return coffee

    raise HTTPException(
        status_code=404,
        detail="Coffee not found"
    )


# ==========================
# 6. Get Coffee by ID
# ==========================

@app.get("/coffees/{coffee_id}", response_model=CoffeeResponse)
def get_coffee(coffee_id: int):
    return find_coffee(coffee_id)


# ==========================
# 7. Create Coffee
# ==========================

@app.post("/coffees", response_model=CoffeeResponse, status_code=201)
def create_coffee(coffee: CoffeeCreate):
    global next_id

    new_coffee = {
        "id": next_id,
        **coffee.model_dump()
    }

    coffees.append(new_coffee)
    next_id += 1

    return new_coffee


# ==========================
# 8. Update Coffee
# ==========================

@app.put("/coffees/{coffee_id}", response_model=CoffeeResponse)
def update_coffee(coffee_id: int, coffee: CoffeeCreate):
    existing = find_coffee(coffee_id)

    existing.update(coffee.model_dump())

    return existing


# ==========================
# 9. Delete Coffee
# ==========================

@app.delete("/coffees/{coffee_id}")
def delete_coffee(coffee_id: int):
    existing = find_coffee(coffee_id)

    coffees.remove(existing)

    return {"message": "Coffee deleted successfully"}


# Order management

class OrderItemCreate(BaseModel):
    coffee_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100)


class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=50)
    items: list[OrderItemCreate] = Field(min_length=1, max_length=50)


class OrderItemResponse(OrderItemCreate):
    coffee_name: str
    unit_price: float
    subtotal: float


OrderStatus = Literal["Pending", "Preparing", "Completed", "Cancelled"]


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderResponse(BaseModel):
    id: int
    customer_name: str
    items: list[OrderItemResponse]
    total_price: float
    status: OrderStatus = "Pending"


orders: list[dict] = []
next_order_id = 1
allowed_transitions = {
    "Pending": {"Preparing", "Cancelled"},
    "Preparing": {"Completed", "Cancelled"},
    "Completed": set(),
    "Cancelled": set(),
}


def find_order(order_id: int):
    for order in orders:
        if order["id"] == order_id:
            return order
    raise HTTPException(status_code=404, detail="Order not found")


@app.post("/orders", response_model=OrderResponse, status_code=201)
async def create_order(order: OrderCreate):
    global next_order_id
    order_items = []
    total_price = Decimal("0.00")

    for item in order.items:
        coffee = find_coffee(item.coffee_id).copy()
        if not coffee["available"]:
            raise HTTPException(status_code=409, detail=f"{coffee['name']} is not available")

        unit_price = Decimal(str(coffee["price"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        subtotal = unit_price * item.quantity
        total_price += subtotal
        order_items.append({
            "coffee_id": item.coffee_id,
            "coffee_name": coffee["name"],
            "quantity": item.quantity,
            "unit_price": float(unit_price),
            "subtotal": float(subtotal),
        })

    new_order = {
        "id": next_order_id,
        "customer_name": order.customer_name,
        "items": order_items,
        "total_price": float(total_price),
        "status": "Pending",
    }
    orders.append(new_order)
    next_order_id += 1
    return new_order


@app.get("/orders", response_model=list[OrderResponse])
async def get_orders():
    return orders


@app.get("/orders/count")
async def count_orders():
    return {"total_orders": len(orders)}


@app.get("/orders/revenue")
async def get_revenue():
    total = sum((Decimal(str(order["total_price"])) for order in orders), Decimal("0.00"))
    return {"total_revenue": float(total)}


@app.get("/orders/search", response_model=list[OrderResponse])
async def search_orders(customer_name: str = Query(min_length=1)):
    query = customer_name.lower()
    return [order for order in orders if query in order["customer_name"].lower()]


@app.get("/orders/{order_id}", response_model=OrderResponse)
async def get_order(order_id: int):
    return find_order(order_id)


@app.delete("/orders/{order_id}")
async def delete_order(order_id: int):
    orders.remove(find_order(order_id))
    return {"message": "Order deleted successfully"}


@app.patch("/orders/{order_id}/status", response_model=OrderResponse)
async def update_order_status(order_id: int, update: OrderStatusUpdate):
    order = find_order(order_id)
    current = order["status"]
    if update.status != current and update.status not in allowed_transitions[current]:
        raise HTTPException(status_code=409, detail=f"Cannot change {current} to {update.status}")
    order["status"] = update.status
    return order
