import os
import sqlite3

ALLOWED_STATUSES = {"pending", "processing", "shipped", "delivered", "cancelled"}


def db_path() -> str:
    return os.getenv("DB_PATH", "./orders.db")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, customer TEXT NOT NULL, "
        "item TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending')"
    )
    if conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO orders (customer, item, status) VALUES (?,?,?)",
            [("Alice", "Laptop", "pending"), ("Bob", "Monitor", "processing"), ("Cara", "Keyboard", "shipped")],
        )
        conn.commit()
    return conn


def get_order(order_id: int) -> dict:
    with connect() as c:
        row = c.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None:
        raise ValueError(f"Order {order_id} not found")
    return dict(row)


def list_orders(status: str | None = None) -> list[dict]:
    with connect() as c:
        if status:
            rows = c.execute("SELECT * FROM orders WHERE status = ?", (status,)).fetchall()
        else:
            rows = c.execute("SELECT * FROM orders").fetchall()
    return [dict(r) for r in rows]


def update_order_status(order_id: int, status: str) -> dict:
    if status not in ALLOWED_STATUSES:
        raise ValueError(f"Invalid status '{status}'. Allowed: {sorted(ALLOWED_STATUSES)}")
    with connect() as c:
        cur = c.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
        c.commit()
        if cur.rowcount == 0:
            raise ValueError(f"Order {order_id} not found")
    return get_order(order_id)
