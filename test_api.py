"""Run the API against a migrated, temporary SQLite file."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient


def run(directory):
    os.environ["DATABASE_URL"] = f"sqlite:///{directory}/coffee.db"
    from database import SessionLocal, engine
    from main import app
    from models import OrderItem
    from seed import seed_menu
    from sqlalchemy import func, select, text

    config = Config(str(Path(__file__).with_name("alembic.ini")))
    command.upgrade(config, "head")
    assert seed_menu() == "Sample menu inserted"
    assert seed_menu() == "Menu already contains data; skipped"
    with TestClient(app) as client:
        def request(method, path, status=200, body=None):
            response = client.request(method, path, json=body)
            assert response.status_code == status, (path, response.status_code, response.text)
            return response.json()

        def order(pairs, status=201):
            items = [{"coffee_id": i, "quantity": q, "unit_price": "0.01"} for i, q in pairs]
            return request("POST", "/orders", status, {"customer_name": "Dara", "items": items})

        assert request("GET", "/coffees/count") == {"total_coffees": 3}
        assert [c["id"] for c in request("GET", "/coffees?category=Hot&max_price=2")] == [1]
        assert request("GET", "/coffees?limit=1&offset=1")[0]["id"] == 2
        assert request("GET", "/coffees/search?name=LaTTe")[0]["id"] == 2
        mocha = {"name": "Mocha", "price": "3.50", "category": "Hot"}
        assert request("POST", "/coffees", 201, mocha)["price"] == "3.50"
        request("DELETE", "/coffees/4")
        request("GET", "/coffees/4", 404)
        request("POST", "/coffees", 422, dict(mocha, price="3.555"))
        assert request("GET", "/orders/summary")["total_order_value"] == "0.00"
        first = order([(1, 2), (2, 1)])
        assert first["total_price"] == "5.50" and first["created_at"]
        assert first["items"][0]["subtotal"] == "3.00"
        assert request("GET", "/coffees/1")["stock"] == 98
        order([(1, 0)], 422)
        order([(1, 1), (999, 1)], 404)
        order([(1, 60), (1, 60)], 409)
        # Force a failure during flush, after the parent and first line were inserted.
        with SessionLocal.begin() as db:
            db.execute(text("""
                CREATE TRIGGER fail_second_item BEFORE INSERT ON order_items
                WHEN NEW.coffee_id = 2 BEGIN SELECT RAISE(ABORT, 'test insert failure'); END
            """))
        with TestClient(app, raise_server_exceptions=False) as failing_client:
            response = failing_client.post("/orders", json={
                "customer_name": "Sokha", "items": [
                    {"coffee_id": 1, "quantity": 1}, {"coffee_id": 2, "quantity": 1},
                ],
            })
            assert response.status_code == 500
        with SessionLocal.begin() as db:
            db.execute(text("DROP TRIGGER fail_second_item"))
        assert request("GET", "/coffees/2")["stock"] == 99
        request("PUT", "/coffees/2", body=dict(mocha, available=False))
        order([(1, 1), (2, 1)], 409)
        assert request("GET", "/coffees/1")["stock"] == 98
        assert request("GET", "/orders/count") == {"total_orders": 1}
        with SessionLocal() as db:
            assert db.scalar(select(func.count(OrderItem.id))) == 2
        request("PUT", "/coffees/1", body=mocha)
        assert request("GET", "/coffees/1")["stock"] == 98
        request("DELETE", "/coffees/1", 409)
        engine.dispose()  # Reopen connections to the persisted database file.
        assert request("GET", "/orders/1") == first
        assert request("GET", "/orders") == request("GET", "/orders/search?customer_name=ARA") == [first]
        assert request("GET", "/orders/revenue") == {"total_revenue": "5.50"}
        assert request("GET", "/orders/summary") == {"total_orders": 1, "total_order_value": "5.50"}
        request("PATCH", "/orders/1/status", 409, {"status": "Completed"})
        assert request("PATCH", "/orders/1/status", body={"status": "Preparing"})["status"] == "Preparing"
        request("DELETE", "/orders/1")
        request("GET", "/orders/1", 404)
        with SessionLocal() as db:
            assert db.scalar(select(func.count(OrderItem.id))) == 0
        request("DELETE", "/coffees/1")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    engine.dispose()


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        run(directory)
    print("SQLite migration and API checks passed.")
