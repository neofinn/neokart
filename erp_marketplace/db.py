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

SEED_STORES = [
    {
        "name": "Harbor Fresh Market",
        "slug": slugify("Harbor Fresh Market"),
        "marketplace_tagline": "Cloud retail ops with one-click marketplace publishing.",
        "contact_email": "hello@harborfresh.example",
        "tax_rate": 0.08,
        "products": [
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
        ],
    },
    {
        "name": "Sunset Bites Kitchen",
        "slug": slugify("Sunset Bites Kitchen"),
        "marketplace_tagline": "Hot meals, prep bowls, and pantry add-ons ready for local pickup.",
        "contact_email": "ops@sunsetbites.example",
        "tax_rate": 0.0825,
        "products": [
            {
                "sku": "SB-1001",
                "name": "Chipotle Chicken Rice Bowl",
                "description": "Protein bowl with charred corn salsa, lime rice, and house sauce.",
                "category": "Prepared Meals",
                "price_cents": 1399,
                "stock_quantity": 26,
                "reorder_level": 8,
                "is_published": 1,
                "image_url": "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=900&q=80",
            },
            {
                "sku": "SB-2102",
                "name": "Cold Brew Latte Pack",
                "description": "Two-bottle cold brew pack for commuters and office drop-offs.",
                "category": "Beverages",
                "price_cents": 899,
                "stock_quantity": 34,
                "reorder_level": 10,
                "is_published": 1,
                "image_url": "https://images.unsplash.com/photo-1461023058943-07fcbe16d735?auto=format&fit=crop&w=900&q=80",
            },
            {
                "sku": "SB-3204",
                "name": "Roasted Veggie Flatbread",
                "description": "Fast-moving evening item built for pickup and quick dine-in turnover.",
                "category": "Bakery",
                "price_cents": 1199,
                "stock_quantity": 14,
                "reorder_level": 6,
                "is_published": 1,
                "image_url": "https://images.unsplash.com/photo-1514326640560-7d063ef2aed5?auto=format&fit=crop&w=900&q=80",
            },
        ],
    },
    {
        "name": "Green Basket Organics",
        "slug": slugify("Green Basket Organics"),
        "marketplace_tagline": "Fresh produce, pantry staples, and healthy bundles for daily ordering.",
        "contact_email": "hello@greenbasket.example",
        "tax_rate": 0.075,
        "products": [
            {
                "sku": "GB-1100",
                "name": "Farm Veggie Bundle",
                "description": "Weekly produce pack with greens, tomatoes, carrots, and herbs.",
                "category": "Produce",
                "price_cents": 1599,
                "stock_quantity": 20,
                "reorder_level": 6,
                "is_published": 1,
                "image_url": "https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&w=900&q=80",
            },
            {
                "sku": "GB-2412",
                "name": "Almond Butter Jar",
                "description": "Organic almond butter sized for pantry refill and subscription-style reorder.",
                "category": "Pantry",
                "price_cents": 1099,
                "stock_quantity": 28,
                "reorder_level": 9,
                "is_published": 1,
                "image_url": "https://images.unsplash.com/photo-1474979266404-7eaacbcd87c5?auto=format&fit=crop&w=900&q=80",
            },
            {
                "sku": "GB-3150",
                "name": "Pressed Citrus Juice",
                "description": "Cold-pressed breakfast juice with a strong attach rate to produce orders.",
                "category": "Beverages",
                "price_cents": 699,
                "stock_quantity": 31,
                "reorder_level": 10,
                "is_published": 1,
                "image_url": "https://images.unsplash.com/photo-1622597467836-f3285f2131b8?auto=format&fit=crop&w=900&q=80",
            },
        ],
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
    for store in SEED_STORES:
        db.execute(
            """
            INSERT INTO stores (name, slug, marketplace_tagline, contact_email, tax_rate, last_synced_at, created_at)
            SELECT ?, ?, ?, ?, ?, ?, ?
            WHERE NOT EXISTS (SELECT 1 FROM stores WHERE slug = ?)
            """,
            (
                store["name"],
                store["slug"],
                store["marketplace_tagline"],
                store["contact_email"],
                store["tax_rate"],
                now,
                now,
                store["slug"],
            ),
        )

        store_row = db.execute("SELECT id, last_synced_at FROM stores WHERE slug = ?", (store["slug"],)).fetchone()
        db.execute(
            "UPDATE stores SET last_synced_at = COALESCE(last_synced_at, ?) WHERE id = ?",
            (now, store_row["id"]),
        )

        existing_products = db.execute(
            "SELECT COUNT(*) AS count FROM products WHERE store_id = ?",
            (store_row["id"],),
        ).fetchone()["count"]
        if existing_products > 0:
            continue

        db.executemany(
            """
            INSERT INTO products (
                store_id, sku, name, description, category, price_cents, stock_quantity,
                reorder_level, is_published, published_at, last_synced_at, image_url, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    store_row["id"],
                    product["sku"],
                    product["name"],
                    product["description"],
                    product["category"],
                    product["price_cents"],
                    product["stock_quantity"],
                    product["reorder_level"],
                    product["is_published"],
                    now if product["is_published"] else None,
                    now if product["is_published"] else None,
                    product["image_url"],
                    now,
                )
                for product in store["products"]
            ],
        )

    primary_store = db.execute("SELECT id FROM stores ORDER BY id LIMIT 1").fetchone()
    store_id = primary_store["id"]
    customer_count = db.execute("SELECT COUNT(*) AS count FROM customers WHERE store_id = ?", (store_id,)).fetchone()[
        "count"
    ]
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
