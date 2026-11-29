"""Add inventory and status, including defaults for existing rows."""
from alembic import op
import sqlalchemy as sa

revision = "002"
down_revision = "001"


def upgrade():
    op.add_column("coffees", sa.Column(
        "stock", sa.Integer, sa.CheckConstraint("stock >= 0", name="ck_coffee_stock"),
        server_default="100", nullable=False,
    ))
    op.add_column("orders", sa.Column(
        "status", sa.String(10),
        sa.CheckConstraint("status IN ('Pending','Preparing','Completed','Cancelled')", name="ck_order_status"),
        server_default="Pending", nullable=False,
    ))


def downgrade():
    op.drop_column("orders", "status")
    op.drop_column("coffees", "stock")
