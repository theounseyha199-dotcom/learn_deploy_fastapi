from decimal import Decimal

from sqlalchemy import select, text

from database import SessionLocal
from models import Coffee


def seed_menu():
    with SessionLocal.begin() as db:
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("LOCK TABLE coffees IN SHARE ROW EXCLUSIVE MODE"))
        if db.scalar(select(Coffee.id).limit(1)) is not None:
            return "Menu already contains data; skipped"
        for name, price, category in [
            ("Espresso", "1.50", "Hot"), ("Iced Latte", "2.50", "Cold"), ("Cappuccino", "3.00", "Hot")
        ]:
            db.add(Coffee(name=name, price=Decimal(price), category=category))
    return "Sample menu inserted"


if __name__ == "__main__":
    print(seed_menu())
