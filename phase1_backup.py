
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
