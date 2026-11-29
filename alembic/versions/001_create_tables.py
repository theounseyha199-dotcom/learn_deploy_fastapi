"""Create the coffee menu and order history."""
from alembic import op
import sqlalchemy as sa

revision = "001"
down_revision = None


def upgrade():
    op.create_table(
        "coffees",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("category", sa.String(4), nullable=False),
        sa.Column("available", sa.Boolean, server_default=sa.true(), nullable=False),
        sa.CheckConstraint("price > 0", name="ck_coffee_price"),
        sa.CheckConstraint("category IN ('Hot', 'Cold')", name="ck_coffee_category"),
    )
    op.create_table(
        "orders",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("customer_name", sa.String(50), nullable=False),
        sa.Column("total_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("total_price >= 0", name="ck_order_total"),
    )
    op.create_table(
        "order_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("coffee_id", sa.Integer, sa.ForeignKey("coffees.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("coffee_name", sa.String(50), nullable=False),
        sa.Column("quantity", sa.Integer, nullable=False),
        sa.Column("unit_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("subtotal", sa.Numeric(12, 2), nullable=False),
        sa.CheckConstraint("quantity BETWEEN 1 AND 100", name="ck_item_quantity"),
        sa.CheckConstraint("unit_price > 0", name="ck_item_price"),
        sa.CheckConstraint("subtotal > 0", name="ck_item_subtotal"),
    )
    for column in ("order_id", "coffee_id"):
        op.create_index(f"ix_order_items_{column}", "order_items", [column])


def downgrade():
    op.drop_table("order_items")
    op.drop_table("orders")
    op.drop_table("coffees")
