# Coffee Shop API · Phase 3

FastAPI stores the menu, orders, and item snapshots in PostgreSQL 17. The API runs on the host. Docker Compose exposes the database on 127.0.0.1 port 5433 and stores its data in the coffee_data volume.

## Run locally

From the extracted coffee-shop-api directory, with Python 3.10+ and Docker Compose available, run

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
chmod 600 .env
docker compose up -d --wait
python -m alembic upgrade head
python seed.py
python -m uvicorn main:app --reload
```

Explore the routes and request schemas at [Swagger UI](http://127.0.0.1:8000/docs). Seeding an empty menu creates Espresso, Iced Latte, and Cappuccino. Running the seed again skips a populated menu. The old in-memory data stays in its original process.

## Try an order

On a freshly seeded database, place an order for two espressos and one iced latte.

```bash
curl -sS http://127.0.0.1:8000/orders -H 'Content-Type: application/json' \
  -d '{"customer_name":"Dara","items":[{"coffee_id":1,"quantity":2},{"coffee_id":2,"quantity":1}]}'
```

The response includes a database-generated ID and timestamp, two item snapshots and a total_price of "5.50". Restart the API, restart PostgreSQL with `docker compose restart postgres`, wait for database readiness, then request `GET /orders` again to verify persistence.

```bash
docker compose exec postgres psql -U coffee_user -d coffee_db -c \
  'SELECT o.id, o.total_price, SUM(i.subtotal) AS calculated_total FROM orders o JOIN order_items i ON i.order_id=o.id GROUP BY o.id ORDER BY o.id'
```

## Menu and order rules

- Each coffee starts with 100 cups unless the client specifies stock. A menu PUT that omits stock preserves the current balance. Each successful order consumes stock once, under row locks acquired in coffee ID order. Cancellation and deletion only change order records. To record returned stock, edit the menu explicitly.
- Failed items or database writes roll back the order, its items and any stock changes together. Existing order items protect their coffee against deletion. Deleting an order also deletes its items.
- Money is returned as two-decimal JSON strings. Revenue and summary include all recorded orders, including cancelled orders.
- Orders start Pending. Pending can move to Preparing or Cancelled. Preparing can move to Completed or Cancelled. Repeating the current status is allowed.
- Coffee listing supports category, max_price, limit and offset. Without a limit the full matching menu is returned. Search and count are available for both coffees and orders. GET /orders/summary returns total_orders and total_order_value.

## Tests and migrations

Run `python test_api.py` to apply migrations and exercise CRUD, filters, inventory rollback, snapshots, foreign keys and status changes on a temporary SQLite file. Use PostgreSQL to verify concurrent row locks. The initial revision creates the three tables. The second adds inventory and order status with defaults for existing rows.

Inspect migration state with `python -m alembic current`. For future model changes, generate a revision with `python -m alembic revision --autogenerate -m "describe change"`, review its upgrade and downgrade, then run `python -m alembic upgrade head`.

Open database-lab.html in a browser to explore filtering and transaction outcomes with sample data. playground.html contains the Phase 2 ordering simulation.
