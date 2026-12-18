import sqlite3
import os
from pathlib import Path

DB_PATH = Path(os.environ.get(
    "DATABASE_PATH",
    str(Path(__file__).resolve().parent / "empanadas-de-mas.db")
))

DB_PATH.parent.mkdir(parents=True, exist_ok=True)

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")

conn.executescript("""
CREATE TABLE IF NOT EXISTS empanadas (
    empanada_id INTEGER PRIMARY KEY,
    flavor TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS orders (
    order_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    pickup_date TEXT NOT NULL,
    order_date TEXT DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'Pending'
        CHECK (status IN (
            'Pending', 'Baked', 'Completed', 'Cancelled'
        ))
);

CREATE TABLE IF NOT EXISTS order_items (
    item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL,
    empanada_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    FOREIGN KEY (empanada_id) REFERENCES empanadas(empanada_id),
    UNIQUE (order_id, empanada_id)
);

INSERT OR IGNORE INTO empanadas VALUES (1, 'pollo');
INSERT OR IGNORE INTO empanadas VALUES (2, 'ropa vieja');
INSERT OR IGNORE INTO empanadas VALUES (3, 'Res');
""")

conn.commit()
conn.close()

print("Database initialized successfully.")