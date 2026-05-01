from sqlite3 import Row
from typing import Optional

from .utils import build_checkout_token, build_invoice_number, utc_now


class InventoryError(ValueError):
    pass


MARKETPLACE_META = {
    "harbor-fresh-market": {
        "tile_label": "Groceries in 18 min",
        "featured_collection": "Pantry Restock",
        "service_mode": "Pickup + Local delivery",
    },
    "sunset-bites-kitchen": {
        "tile_label": "Hot food in 22 min",
        "featured_collection": "Lunch Rush",
        "service_mode": "Pickup ready meals",
    },
    "green-basket-organics": {
        "tile_label": "Fresh baskets in 26 min",
        "featured_collection": "Healthy Essentials",
        "service_mode": "Produce + pantry",
    },
}


def _primary_store_id(db) -> Optional[int]:
    store = get_store(db)
    return store["id"] if store else None


def get_store(db) -> Row:
    return db.execute("SELECT * FROM stores ORDER BY id LIMIT 1").fetchone()


def get_store_by_slug(db, slug: str) -> Row:
    return db.execute("SELECT * FROM stores WHERE slug = ?", (slug,)).fetchone()


def dashboard_stats(db) -> dict:
    store = get_store(db)
    if store is None:
        return {
            "revenue_today": 0,
            "product_count": 0,
            "total_units": 0,
            "published_count": 0,
            "low_stock": 0,
            "invoice_count": 0,
            "queued_checkouts": 0,
            "last_synced_at": None,
        }

    store_id = store["id"]
    revenue_today = db.execute(
        """
        SELECT COALESCE(SUM(total_cents), 0) AS total
        FROM invoices
        WHERE store_id = ? AND date(created_at) = date('now')
        """,
        (store_id,),
    ).fetchone()["total"]
    product_count = db.execute(
        "SELECT COUNT(*) AS count FROM products WHERE store_id = ?",
        (store_id,),
    ).fetchone()["count"]
    total_units = db.execute(
        "SELECT COALESCE(SUM(stock_quantity), 0) AS count FROM products WHERE store_id = ?",
        (store_id,),
    ).fetchone()["count"]
    published_count = db.execute(
        """
        SELECT COUNT(*) AS count
        FROM products
        WHERE store_id = ? AND is_published = 1 AND status = 'active'
        """,
        (store_id,),
    ).fetchone()["count"]
    low_stock = db.execute(
        """
        SELECT COUNT(*) AS count
        FROM products
        WHERE store_id = ? AND stock_quantity <= reorder_level
        """,
        (store_id,),
    ).fetchone()["count"]
    invoice_count = db.execute(
        "SELECT COUNT(*) AS count FROM invoices WHERE store_id = ?",
        (store_id,),
    ).fetchone()["count"]
    queued_checkouts = db.execute(
        """
        SELECT COUNT(*) AS count
        FROM checkout_sessions
        WHERE store_id = ? AND status = 'queued'
        """,
        (store_id,),
    ).fetchone()["count"]
    return {
        "revenue_today": revenue_today,
        "product_count": product_count,
        "total_units": total_units,
        "published_count": published_count,
        "low_stock": low_stock,
        "invoice_count": invoice_count,
        "queued_checkouts": queued_checkouts,
        "last_synced_at": store["last_synced_at"] if store else None,
    }


def list_products(db, store_id: Optional[int] = None):
    store_id = store_id or _primary_store_id(db)
    return db.execute(
        """
        SELECT *
        FROM products
        WHERE store_id = ?
        ORDER BY
            CASE WHEN stock_quantity <= reorder_level THEN 0 ELSE 1 END,
            name
        """,
        (store_id,),
    ).fetchall()


def list_public_products(db, slug: str):
    return db.execute(
        """
        SELECT products.*
        FROM products
        JOIN stores ON stores.id = products.store_id
        WHERE stores.slug = ?
          AND products.status = 'active'
          AND products.is_published = 1
          AND products.stock_quantity > 0
        ORDER BY products.category, products.name
        """,
        (slug,),
    ).fetchall()


def low_stock_products(db, limit: int = 8, store_id: Optional[int] = None):
    store_id = store_id or _primary_store_id(db)
    return db.execute(
        """
        SELECT *
        FROM products
        WHERE store_id = ? AND stock_quantity <= reorder_level
        ORDER BY stock_quantity ASC, name
        LIMIT ?
        """,
        (store_id, limit),
    ).fetchall()


def list_customers(db, store_id: Optional[int] = None):
    store_id = store_id or _primary_store_id(db)
    return db.execute("SELECT * FROM customers WHERE store_id = ? ORDER BY name", (store_id,)).fetchall()


def list_recent_invoices(db, limit: int = 6, store_id: Optional[int] = None):
    store_id = store_id or _primary_store_id(db)
    return db.execute(
        """
        SELECT invoices.*, customers.name AS customer_name
        FROM invoices
        LEFT JOIN customers ON customers.id = invoices.customer_id
        WHERE invoices.store_id = ?
        ORDER BY invoices.created_at DESC, invoices.id DESC
        LIMIT ?
        """,
        (store_id, limit),
    ).fetchall()


def list_sync_runs(db, limit: int = 6, store_id: Optional[int] = None):
    store_id = store_id or _primary_store_id(db)
    return db.execute(
        "SELECT * FROM sync_runs WHERE store_id = ? ORDER BY synced_at DESC, id DESC LIMIT ?",
        (store_id, limit),
    ).fetchall()


def list_checkout_queue(db, limit: int = 30, store_id: Optional[int] = None):
    store_id = store_id or _primary_store_id(db)
    return db.execute(
        """
        SELECT
            checkout_sessions.*,
            COUNT(checkout_session_items.id) AS line_count,
            COALESCE(SUM(checkout_session_items.quantity), 0) AS unit_count
        FROM checkout_sessions
        LEFT JOIN checkout_session_items
            ON checkout_session_items.checkout_session_id = checkout_sessions.id
        WHERE checkout_sessions.store_id = ? AND checkout_sessions.status = 'queued'
        GROUP BY checkout_sessions.id
        ORDER BY checkout_sessions.created_at ASC, checkout_sessions.id ASC
        LIMIT ?
        """,
        (store_id, limit),
    ).fetchall()


def list_recent_checkout_sessions(db, limit: int = 6, store_id: Optional[int] = None):
    store_id = store_id or _primary_store_id(db)
    return db.execute(
        """
        SELECT
            checkout_sessions.*,
            COUNT(checkout_session_items.id) AS line_count,
            COALESCE(SUM(checkout_session_items.quantity), 0) AS unit_count
        FROM checkout_sessions
        LEFT JOIN checkout_session_items
            ON checkout_session_items.checkout_session_id = checkout_sessions.id
        WHERE checkout_sessions.store_id = ?
        GROUP BY checkout_sessions.id
        ORDER BY checkout_sessions.created_at DESC, checkout_sessions.id DESC
        LIMIT ?
        """,
        (store_id, limit),
    ).fetchall()


def list_marketplace_stores(db):
    rows = db.execute(
        """
        SELECT
            stores.*,
            COUNT(products.id) AS live_product_count,
            COALESCE(SUM(products.stock_quantity), 0) AS live_stock_units,
            MIN(products.price_cents) AS price_floor_cents,
            MAX(products.price_cents) AS price_ceiling_cents,
            MAX(products.last_synced_at) AS catalog_updated_at,
            (
                SELECT image_url
                FROM products featured
                WHERE featured.store_id = stores.id
                  AND featured.is_published = 1
                  AND featured.status = 'active'
                  AND featured.stock_quantity > 0
                  AND featured.image_url != ''
                ORDER BY featured.published_at DESC, featured.id DESC
                LIMIT 1
            ) AS hero_image_url
        FROM stores
        LEFT JOIN products
            ON products.store_id = stores.id
           AND products.is_published = 1
           AND products.status = 'active'
           AND products.stock_quantity > 0
        GROUP BY stores.id
        ORDER BY stores.name
        """
    ).fetchall()

    storefronts = []
    for row in rows:
        meta = MARKETPLACE_META.get(row["slug"], {})
        storefronts.append(
            {
                "id": row["id"],
                "name": row["name"],
                "slug": row["slug"],
                "marketplace_tagline": row["marketplace_tagline"],
                "contact_email": row["contact_email"],
                "last_synced_at": row["last_synced_at"],
                "catalog_updated_at": row["catalog_updated_at"],
                "live_product_count": row["live_product_count"],
                "live_stock_units": row["live_stock_units"],
                "price_floor_cents": row["price_floor_cents"] or 0,
                "price_ceiling_cents": row["price_ceiling_cents"] or 0,
                "hero_image_url": row["hero_image_url"] or "",
                "tile_label": meta.get("tile_label", "Live now"),
                "featured_collection": meta.get("featured_collection", "Top picks"),
                "service_mode": meta.get("service_mode", "Store pickup"),
            }
        )
    return storefronts


def published_products(db, slug: str):
    return db.execute(
        """
        SELECT products.*, stores.name AS store_name, stores.marketplace_tagline, stores.last_synced_at, stores.slug
        FROM products
        JOIN stores ON stores.id = products.store_id
        WHERE stores.slug = ? AND products.is_published = 1 AND products.status = 'active'
        ORDER BY products.category, products.name
        """,
        (slug,),
    ).fetchall()


def _prepare_line_items(
    db,
    line_items: list,
    require_published: bool = False,
    require_store_id: Optional[int] = None,
):
    if not line_items:
        raise InventoryError("Add at least one item to continue.")

    product_ids = sorted({item["product_id"] for item in line_items})
    placeholders = ",".join("?" for _ in product_ids)
    products = db.execute(f"SELECT * FROM products WHERE id IN ({placeholders})", product_ids).fetchall()
    by_id = {product["id"]: product for product in products}

    subtotal_cents = 0
    prepared_lines = []
    for item in line_items:
        product = by_id.get(item["product_id"])
        if product is None:
            raise InventoryError("One of the selected products no longer exists.")

        quantity = item["quantity"]
        if quantity <= 0:
            raise InventoryError("Item quantity must be at least 1.")

        if require_store_id is not None and product["store_id"] != require_store_id:
            raise InventoryError(f"{product['name']} belongs to another storefront.")

        if require_published and (product["is_published"] != 1 or product["status"] != "active"):
            raise InventoryError(f"{product['name']} is not available for self-checkout.")

        if quantity > product["stock_quantity"]:
            raise InventoryError(f"Not enough stock for {product['name']}.")

        line_total = product["price_cents"] * quantity
        subtotal_cents += line_total
        prepared_lines.append(
            {
                "product_id": product["id"],
                "description": product["name"],
                "sku": product["sku"],
                "quantity": quantity,
                "unit_price_cents": product["price_cents"],
                "line_total_cents": line_total,
            }
        )

    return prepared_lines, subtotal_cents


def create_invoice(
    db,
    customer_id,
    payment_method: str,
    notes: str,
    line_items: list,
    tax_rate: float,
    store_id: Optional[int] = None,
) -> int:
    store_id = store_id or _primary_store_id(db)
    prepared_lines, subtotal_cents = _prepare_line_items(db, line_items, require_store_id=store_id)

    tax_cents = int(round(subtotal_cents * tax_rate))
    total_cents = subtotal_cents + tax_cents
    invoice_number = build_invoice_number(
        db.execute("SELECT COUNT(*) AS count FROM invoices").fetchone()["count"] + 1
    )
    now = utc_now()
    store = db.execute("SELECT * FROM stores WHERE id = ?", (store_id,)).fetchone()

    with db:
        invoice_id = db.execute(
            """
            INSERT INTO invoices (
                store_id, invoice_number, customer_id, payment_method,
                subtotal_cents, tax_cents, total_cents, notes, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                store["id"],
                invoice_number,
                customer_id,
                payment_method,
                subtotal_cents,
                tax_cents,
                total_cents,
                notes,
                now,
            ),
        ).lastrowid

        db.executemany(
            """
            INSERT INTO invoice_items (
                invoice_id, product_id, description, quantity, unit_price_cents, line_total_cents
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    invoice_id,
                    line["product_id"],
                    line["description"],
                    line["quantity"],
                    line["unit_price_cents"],
                    line["line_total_cents"],
                )
                for line in prepared_lines
            ],
        )

        db.executemany(
            "UPDATE products SET stock_quantity = stock_quantity - ? WHERE id = ?",
            [(line["quantity"], line["product_id"]) for line in prepared_lines],
        )

    return invoice_id


def create_checkout_session(db, slug: str, customer_name: str, customer_phone: str, notes: str, line_items: list):
    store = get_store_by_slug(db, slug)
    if store is None:
        raise InventoryError("Storefront is unavailable.")

    prepared_lines, subtotal_cents = _prepare_line_items(
        db,
        line_items,
        require_published=True,
        require_store_id=store["id"],
    )
    tax_cents = int(round(subtotal_cents * store["tax_rate"]))
    total_cents = subtotal_cents + tax_cents
    next_sequence = db.execute("SELECT COALESCE(MAX(id), 0) + 1 AS seq FROM checkout_sessions").fetchone()["seq"]
    token_code = build_checkout_token(next_sequence)
    now = utc_now()

    with db:
        session_id = db.execute(
            """
            INSERT INTO checkout_sessions (
                store_id, token_code, customer_name, customer_phone, notes,
                status, subtotal_cents, tax_cents, total_cents, created_at
            )
            VALUES (?, ?, ?, ?, ?, 'queued', ?, ?, ?, ?)
            """,
            (
                store["id"],
                token_code,
                customer_name or "Walk-in Customer",
                customer_phone or "",
                notes or "",
                subtotal_cents,
                tax_cents,
                total_cents,
                now,
            ),
        ).lastrowid

        db.executemany(
            """
            INSERT INTO checkout_session_items (
                checkout_session_id, product_id, description, sku, quantity, unit_price_cents, line_total_cents
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    session_id,
                    line["product_id"],
                    line["description"],
                    line["sku"],
                    line["quantity"],
                    line["unit_price_cents"],
                    line["line_total_cents"],
                )
                for line in prepared_lines
            ],
        )

    return token_code, session_id


def get_checkout_session_by_token(db, token_code: str):
    return db.execute("SELECT * FROM checkout_sessions WHERE token_code = ?", (token_code,)).fetchone()


def get_checkout_session(db, token_code: str):
    session = db.execute(
        """
        SELECT checkout_sessions.*, stores.name AS store_name, stores.slug, stores.tax_rate
        FROM checkout_sessions
        JOIN stores ON stores.id = checkout_sessions.store_id
        WHERE checkout_sessions.token_code = ?
        """,
        (token_code,),
    ).fetchone()
    if session is None:
        return None, []

    items = db.execute(
        """
        SELECT *
        FROM checkout_session_items
        WHERE checkout_session_id = ?
        ORDER BY id
        """,
        (session["id"],),
    ).fetchall()
    return session, items


def redeem_checkout_session(db, token_code: str, payment_method: str, cashier_notes: str = ""):
    session, items = get_checkout_session(db, token_code)
    if session is None:
        raise InventoryError("Checkout token was not found.")
    if session["status"] != "queued":
        raise InventoryError("This token has already been processed.")

    walk_in = db.execute(
        "SELECT id FROM customers WHERE name = 'Walk-in Customer' ORDER BY id LIMIT 1"
    ).fetchone()
    customer_id = walk_in["id"] if walk_in else None

    line_items = [{"product_id": item["product_id"], "quantity": item["quantity"]} for item in items]

    notes = f"Self-checkout token {token_code}"
    if session["notes"]:
        notes += f" | Customer note: {session['notes']}"
    if cashier_notes:
        notes += f" | Cashier note: {cashier_notes.strip()}"

    invoice_id = create_invoice(
        db,
        customer_id=customer_id,
        payment_method=payment_method,
        notes=notes,
        line_items=line_items,
        tax_rate=session["tax_rate"],
        store_id=session["store_id"],
    )

    now = utc_now()
    db.execute(
        """
        UPDATE checkout_sessions
        SET status = 'paid',
            paid_at = ?,
            queue_cleared_at = ?,
            cashier_notes = ?,
            invoice_id = ?
        WHERE token_code = ?
        """,
        (now, now, cashier_notes.strip(), invoice_id, token_code),
    )
    db.commit()

    return invoice_id


def get_invoice(db, invoice_id: int):
    invoice = db.execute(
        """
        SELECT invoices.*, customers.name AS customer_name, customers.phone AS customer_phone,
               customers.email AS customer_email, customers.address AS customer_address
        FROM invoices
        LEFT JOIN customers ON customers.id = invoices.customer_id
        WHERE invoices.id = ?
        """,
        (invoice_id,),
    ).fetchone()
    if invoice is None:
        return None, []

    items = db.execute(
        """
        SELECT invoice_items.*, products.sku
        FROM invoice_items
        JOIN products ON products.id = invoice_items.product_id
        WHERE invoice_items.invoice_id = ?
        ORDER BY invoice_items.id
        """,
        (invoice_id,),
    ).fetchall()
    return invoice, items


def sync_marketplace(db, store_id: Optional[int] = None) -> int:
    store_id = store_id or _primary_store_id(db)
    store = db.execute("SELECT * FROM stores WHERE id = ?", (store_id,)).fetchone()
    if store is None:
        raise InventoryError("Store is not configured.")

    published_count = db.execute(
        """
        SELECT COUNT(*) AS count
        FROM products
        WHERE store_id = ? AND is_published = 1 AND status = 'active'
        """,
        (store["id"],),
    ).fetchone()["count"]
    now = utc_now()

    with db:
        db.execute("UPDATE stores SET last_synced_at = ? WHERE id = ?", (now, store["id"]))
        db.execute(
            """
            UPDATE products
            SET last_synced_at = ?, published_at = COALESCE(published_at, ?)
            WHERE store_id = ? AND is_published = 1 AND status = 'active'
            """,
            (now, now, store["id"]),
        )
        db.execute(
            "INSERT INTO sync_runs (store_id, published_count, notes, synced_at) VALUES (?, ?, ?, ?)",
            (
                store["id"],
                published_count,
                "Marketplace catalog refreshed from live inventory.",
                now,
            ),
        )

    return published_count
