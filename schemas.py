from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

Money = Annotated[Decimal, PlainSerializer(lambda amount: format(amount, ".2f"), return_type=str, when_used="json")]
Category = Literal["Hot", "Cold"]
OrderStatus = Literal["Pending", "Preparing", "Completed", "Cancelled"]


class CoffeeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=50)
    price: Money = Field(gt=0, max_digits=10, decimal_places=2)
    category: Category
    available: bool = True
    stock: int = Field(default=100, ge=0, le=2147483647)


class CoffeeResponse(CoffeeCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int


class OrderItemCreate(BaseModel):
    coffee_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100)


class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=50)
    items: list[OrderItemCreate] = Field(min_length=1, max_length=50)


class OrderItemResponse(OrderItemCreate):
    model_config = ConfigDict(from_attributes=True)
    coffee_name: str
    unit_price: Money
    subtotal: Money


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    customer_name: str
    items: list[OrderItemResponse]
    total_price: Money
    status: OrderStatus
    created_at: datetime


class OrderSummary(BaseModel):
    total_orders: int
    total_order_value: Money
