"""SQLite schema and connection boundary (Data Access layer)."""
import sqlite3
from pathlib import Path
from contextlib import contextmanager

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS category(id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS product(id TEXT PRIMARY KEY, category_id TEXT NOT NULL REFERENCES category(id),
 name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', quantity INTEGER NOT NULL CHECK(quantity >= 0),
 price_cents INTEGER NOT NULL CHECK(price_cents >= 0), barcode TEXT UNIQUE, reorder_level INTEGER NOT NULL DEFAULT 0,
 order_quantity INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS member(id TEXT PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL UNIQUE, points INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS discount(id TEXT PRIMARY KEY, description TEXT NOT NULL, start_date TEXT NOT NULL,
 duration_days INTEGER NOT NULL, percent INTEGER NOT NULL CHECK(percent BETWEEN 0 AND 100), applies_to TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS vendor(id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', category_id TEXT REFERENCES category(id));
CREATE TABLE IF NOT EXISTS storekeeper(username TEXT PRIMARY KEY, password_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sale(id INTEGER PRIMARY KEY AUTOINCREMENT, member_id TEXT REFERENCES member(id),
 sold_at TEXT NOT NULL, subtotal_cents INTEGER NOT NULL, discount_cents INTEGER NOT NULL, total_cents INTEGER NOT NULL,
 cash_cents INTEGER NOT NULL, points_redeemed INTEGER NOT NULL DEFAULT 0, points_earned INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sale_item(sale_id INTEGER NOT NULL REFERENCES sale(id), product_id TEXT NOT NULL REFERENCES product(id),
 quantity INTEGER NOT NULL CHECK(quantity > 0), unit_price_cents INTEGER NOT NULL, PRIMARY KEY(sale_id, product_id));
"""

class Database:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys = ON')
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
    def initialize(self):
        with self.connect() as db: db.executescript(SCHEMA)
