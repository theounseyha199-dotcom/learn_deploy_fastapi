from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class Coffee(Base):
    __tablename__ = "coffees"
    __table_args__ = (
        CheckConstraint("price > 0", name="ck_coffee_price"),
        CheckConstraint("category IN ('Hot', 'Cold')", name="ck_coffee_category"),
        CheckConstraint("stock >= 0", name="ck_coffee_stock"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    category: Mapped[str] = mapped_column(String(4))
    available: Mapped[bool] = mapped_column(server_default=true())
    stock: Mapped[int] = mapped_column(server_default="100")
    items: Mapped[list["OrderItem"]] = relationship(back_populates="coffee", passive_deletes="all")


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("total_price >= 0", name="ck_order_total"),
        CheckConstraint("status IN ('Pending','Preparing','Completed','Cancelled')", name="ck_order_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_name: Mapped[str] = mapped_column(String(50))
    total_price: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status: Mapped[str] = mapped_column(String(10), server_default="Pending")
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", passive_deletes=True, order_by="OrderItem.id"
    )


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity BETWEEN 1 AND 100", name="ck_item_quantity"),
        CheckConstraint("unit_price > 0", name="ck_item_price"),
        CheckConstraint("subtotal > 0", name="ck_item_subtotal"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    coffee_id: Mapped[int] = mapped_column(ForeignKey("coffees.id", ondelete="RESTRICT"), index=True)
    coffee_name: Mapped[str] = mapped_column(String(50))
    quantity: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    order: Mapped[Order] = relationship(back_populates="items")
    coffee: Mapped[Coffee] = relationship(back_populates="items")
