import sqlite3
from pathlib import Path

from flask import current_app, g

from .utils import slugify, utc_now

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS stores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    marketplace_tagline TEXT NOT NULL,
    contact_email TEXT NOT NULL,
    tax_rate REAL NOT NULL DEFAULT 0.08,
    last_synced_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id INTEGER NOT NULL,
    sku TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'General',
    price_cents INTEGER NOT NULL,
    stock_quantity INTEGER NOT NULL DEFAULT 0,
    reorder_level INTEGER NOT NULL DEFAULT 5,
    is_published INTEGER NOT NULL DEFAULT 0,
    published_at TEXT,
    last_synced_at TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    image_url TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (store_id) REFERENCES stores (id)
);

CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    address TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (store_id) REFERENCES stores (id)
);

CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id INTEGER NOT NULL,
    invoice_number TEXT NOT NULL UNIQUE,
    customer_id INTEGER,
    payment_method TEXT NOT NULL DEFAULT 'cash',
    subtotal_cents INTEGER NOT NULL,
    tax_cents INTEGER NOT NULL,
    total_cents INTEGER NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (store_id) REFERENCES stores (id),
    FOREIGN KEY (customer_id) REFERENCES customers (id)
);

CREATE TABLE IF NOT EXISTS invoice_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    description TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_cents INTEGER NOT NULL,
    line_total_cents INTEGER NOT NULL,
    FOREIGN KEY (invoice_id) REFERENCES invoices (id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products (id)
);

CREATE TABLE IF NOT EXISTS checkout_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id INTEGER NOT NULL,
    token_code TEXT NOT NULL UNIQUE,
    customer_name TEXT NOT NULL DEFAULT 'Walk-in Customer',
    customer_phone TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'queued',
    subtotal_cents INTEGER NOT NULL,
    tax_cents INTEGER NOT NULL,
    total_cents INTEGER NOT NULL,
    invoice_id INTEGER,
    cashier_notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    paid_at TEXT,
    queue_cleared_at TEXT,
    FOREIGN KEY (store_id) REFERENCES stores (id),
    FOREIGN KEY (invoice_id) REFERENCES invoices (id)
);

CREATE TABLE IF NOT EXISTS checkout_session_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    checkout_session_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    description TEXT NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_cents INTEGER NOT NULL,
    line_total_cents INTEGER NOT NULL,
    FOREIGN KEY (checkout_session_id) REFERENCES checkout_sessions (id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products (id)
);

CREATE TABLE IF NOT EXISTS sync_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id INTEGER NOT NULL,
    published_count INTEGER NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    synced_at TEXT NOT NULL,
    FOREIGN KEY (store_id) REFERENCES stores (id)
);

CREATE INDEX IF NOT EXISTS idx_checkout_status_created
ON checkout_sessions (status, created_at);
"""

SEED_PRODUCTS = [
    {
        "sku": "AR-1001",
        "name": "Arabica Roast 1kg",
        "description": "Single-origin coffee beans for cafes and premium retail shelves.",
        "category": "Beverages",
        "price_cents": 1899,
        "stock_quantity": 42,
        "reorder_level": 12,
        "is_published": 1,
        "image_url": "https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=900&q=80",
    },
    {
        "sku": "FD-2201",
        "name": "Fresh Dough Pizza Base",
        "description": "Ready-to-bake pizza base for rapid dispatch orders.",
        "category": "Bakery",
        "price_cents": 499,
        "stock_quantity": 60,
        "reorder_level": 15,
        "is_published": 1,
        "image_url": "https://images.unsplash.com/photo-1513104890138-7c749659a591?auto=format&fit=crop&w=900&q=80",
    },
    {
        "sku": "SN-4510",
        "name": "Trail Mix Snack Cup",
        "description": "Impulse-purchase snack cup suitable for checkout zones and delivery bundles.",
        "category": "Snacks",
        "price_cents": 349,
        "stock_quantity": 18,
        "reorder_level": 20,
        "is_published": 1,
        "image_url": "https://images.unsplash.com/photo-1504754524776-8f4f37790ca0?auto=format&fit=crop&w=900&q=80",
    },
]

SEED_CUSTOMERS = [
    {"name": "Walk-in Customer", "phone": "", "email": "", "address": ""},
    {
        "name": "Sunset Offices",
        "phone": "+1 415 555 0192",
        "email": "ops@sunsetoffices.com",
        "address": "Market Street, San Francisco",
    },
]


def get_db():
    if "db" not in g:
        database_path = Path(current_app.config["DATABASE"])
        database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(database_path)
        connection.row_factory = sqlite3.Row
        g.db = connection
    return g.db


def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    seed_data(db)
    db.commit()


def seed_data(db):
    now = utc_now()
    db.execute(
        """
        INSERT INTO stores (name, slug, marketplace_tagline, contact_email, tax_rate, created_at)
        SELECT ?, ?, ?, ?, ?, ?
        WHERE NOT EXISTS (SELECT 1 FROM stores)
        """,
        (
            "Harbor Fresh Market",
            slugify("Harbor Fresh Market"),
            "Cloud retail ops with one-click marketplace publishing.",
            "hello@harborfresh.example",
            0.08,
            now,
        ),
    )
    store = db.execute("SELECT id FROM stores LIMIT 1").fetchone()
    store_id = store["id"]

    product_count = db.execute("SELECT COUNT(*) AS count FROM products").fetchone()["count"]
    if product_count == 0:
        db.executemany(
            """
            INSERT INTO products (
                store_id, sku, name, description, category, price_cents, stock_quantity,
                reorder_level, is_published, published_at, image_url, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    store_id,
                    product["sku"],
                    product["name"],
                    product["description"],
                    product["category"],
                    product["price_cents"],
                    product["stock_quantity"],
                    product["reorder_level"],
                    product["is_published"],
                    now if product["is_published"] else None,
                    product["image_url"],
                    now,
                )
                for product in SEED_PRODUCTS
            ],
        )

    customer_count = db.execute("SELECT COUNT(*) AS count FROM customers").fetchone()["count"]
    if customer_count == 0:
        db.executemany(
            """
            INSERT INTO customers (store_id, name, phone, email, address, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (store_id, customer["name"], customer["phone"], customer["email"], customer["address"], now)
                for customer in SEED_CUSTOMERS
            ],
        )


def init_app(app):
    app.teardown_appcontext(close_db)
