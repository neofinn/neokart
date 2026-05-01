import os
from pathlib import Path
from sqlite3 import IntegrityError

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_from_directory, url_for

from .db import get_db, init_app, init_db
from .services import (
    InventoryError,
    create_checkout_session,
    create_invoice,
    dashboard_stats,
    get_checkout_session,
    get_checkout_session_by_token,
    get_invoice,
    list_marketplace_stores,
    get_store,
    get_store_by_slug,
    list_checkout_queue,
    list_customers,
    list_products,
    list_public_products,
    list_recent_checkout_sessions,
    list_recent_invoices,
    list_sync_runs,
    low_stock_products,
    published_products,
    redeem_checkout_session,
    sync_marketplace,
)
from .utils import format_currency, format_datetime, money_to_cents, qr_svg, safe_int, utc_now


def create_app(test_config=None):
    default_instance_path = Path(
        os.environ.get("NEOKART_DATA_DIR", Path(__file__).resolve().parent.parent / "instance")
    )
    app = Flask(__name__, instance_path=str(default_instance_path))
    app.config.from_mapping(
        SECRET_KEY="retail-ops-dev",
        DATABASE=str(Path(app.instance_path) / "retail_erp.sqlite"),
    )

    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    init_app(app)

    app.jinja_env.filters["money"] = format_currency
    app.jinja_env.filters["datetime"] = format_datetime

    with app.app_context():
        init_db()

    def parse_line_items(form_data):
        line_items = []
        product_ids = form_data.getlist("product_id")
        quantities = form_data.getlist("quantity")
        for product_id, quantity in zip(product_ids, quantities):
            parsed_product_id = safe_int(product_id)
            parsed_quantity = safe_int(quantity)
            if parsed_product_id and parsed_quantity:
                line_items.append({"product_id": parsed_product_id, "quantity": parsed_quantity})
        return line_items

    @app.context_processor
    def inject_store():
        store = get_store(get_db())
        return {"store": store}

    @app.route("/")
    def dashboard():
        db = get_db()
        store = get_store(db)
        entry_url = url_for("self_checkout", slug=store["slug"], _external=True) if store else None
        entry_qr_svg = qr_svg(entry_url) if entry_url else None
        return render_template(
            "dashboard.html",
            stats=dashboard_stats(db),
            low_stock=low_stock_products(db),
            recent_invoices=list_recent_invoices(db),
            sync_runs=list_sync_runs(db),
            checkout_queue=list_checkout_queue(db, limit=6),
            recent_checkouts=list_recent_checkout_sessions(db, limit=6),
            entry_url=entry_url,
            entry_qr_svg=entry_qr_svg,
        )

    @app.route("/products", methods=("GET", "POST"))
    def products():
        db = get_db()
        if request.method == "POST":
            sku = request.form.get("sku", "").strip().upper()
            name = request.form.get("name", "").strip()
            category = request.form.get("category", "").strip() or "General"
            description = request.form.get("description", "").strip()
            price_cents = money_to_cents(request.form.get("price", "0"))
            stock_quantity = safe_int(request.form.get("stock_quantity"))
            reorder_level = safe_int(request.form.get("reorder_level"), 5)
            image_url = request.form.get("image_url", "").strip()
            is_published = 1 if request.form.get("is_published") == "on" else 0

            if not sku or not name or price_cents <= 0:
                flash("SKU, product name, and a valid selling price are required.", "error")
            else:
                try:
                    db.execute(
                        """
                        INSERT INTO products (
                            store_id, sku, name, description, category, price_cents, stock_quantity,
                            reorder_level, is_published, published_at, image_url, created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            get_store(db)["id"],
                            sku,
                            name,
                            description,
                            category,
                            price_cents,
                            stock_quantity,
                            reorder_level,
                            is_published,
                            utc_now() if is_published else None,
                            image_url,
                            utc_now(),
                        ),
                    )
                    db.commit()
                    flash(f"{name} was added to inventory.", "success")
                except IntegrityError:
                    flash("That SKU already exists. Try a unique code.", "error")

            return redirect(url_for("products"))

        return render_template("products.html", products=list_products(db))

    @app.post("/products/<int:product_id>/stock")
    def adjust_product_stock(product_id: int):
        db = get_db()
        delta = safe_int(request.form.get("delta"))
        db.execute(
            "UPDATE products SET stock_quantity = MAX(stock_quantity + ?, 0) WHERE id = ?",
            (delta, product_id),
        )
        db.commit()
        flash("Inventory quantity updated.", "success")
        return redirect(url_for("products"))

    @app.post("/products/<int:product_id>/publish")
    def toggle_product_publish(product_id: int):
        db = get_db()
        next_state = 1 if request.form.get("publish") == "1" else 0
        db.execute(
            """
            UPDATE products
            SET is_published = ?, published_at = CASE WHEN ? = 1 THEN COALESCE(published_at, ?) ELSE NULL END
            WHERE id = ?
            """,
            (next_state, next_state, utc_now(), product_id),
        )
        db.commit()
        flash("Marketplace listing updated.", "success")
        return redirect(url_for("products"))

    @app.route("/customers", methods=("GET", "POST"))
    def customers():
        db = get_db()
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            phone = request.form.get("phone", "").strip()
            email = request.form.get("email", "").strip()
            address = request.form.get("address", "").strip()

            if not name:
                flash("Customer name is required.", "error")
            else:
                db.execute(
                    """
                    INSERT INTO customers (store_id, name, phone, email, address, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (get_store(db)["id"], name, phone, email, address, utc_now()),
                )
                db.commit()
                flash(f"{name} was saved to the customer book.", "success")
            return redirect(url_for("customers"))

        return render_template("customers.html", customers=list_customers(db))

    @app.route("/invoices/new", methods=("GET", "POST"))
    def new_invoice():
        db = get_db()
        customers = list_customers(db)
        active_products = [product for product in list_products(db) if product["status"] == "active"]

        if request.method == "POST":
            customer_id = safe_int(request.form.get("customer_id")) or None
            payment_method = request.form.get("payment_method", "cash").strip() or "cash"
            notes = request.form.get("notes", "").strip()
            line_items = parse_line_items(request.form)

            if customer_id is None:
                walk_in = db.execute(
                    "SELECT id FROM customers WHERE name = 'Walk-in Customer' ORDER BY id LIMIT 1"
                ).fetchone()
                customer_id = walk_in["id"] if walk_in else None

            try:
                invoice_id = create_invoice(
                    db,
                    customer_id=customer_id,
                    payment_method=payment_method,
                    notes=notes,
                    line_items=line_items,
                    tax_rate=get_store(db)["tax_rate"],
                )
            except InventoryError as error:
                flash(str(error), "error")
            else:
                flash("Bill generated and stock deducted successfully.", "success")
                return redirect(url_for("invoice_detail", invoice_id=invoice_id))

        return render_template("invoice_form.html", customers=customers, products=active_products)

    @app.get("/invoices/<int:invoice_id>")
    def invoice_detail(invoice_id: int):
        invoice, items = get_invoice(get_db(), invoice_id)
        if invoice is None:
            abort(404)
        return render_template("invoice_detail.html", invoice=invoice, items=items)

    @app.get("/checkout-queue")
    def checkout_queue():
        db = get_db()
        token = request.args.get("token", "").strip().upper()
        focused_session, focused_items = (None, [])
        if token:
            focused_session, focused_items = get_checkout_session(db, token)
            if focused_session is None:
                flash("Token not found in queue.", "error")

        return render_template(
            "checkout_queue.html",
            queue=list_checkout_queue(db, limit=50),
            focused_session=focused_session,
            focused_items=focused_items,
            token_query=token,
        )

    @app.post("/checkout-queue/find")
    def checkout_queue_find():
        token = request.form.get("token_code", "").strip().upper()
        if not token:
            flash("Enter or scan a token.", "error")
            return redirect(url_for("checkout_queue"))
        return redirect(url_for("checkout_queue", token=token))

    @app.get("/cashier/redeem/<token_code>")
    def cashier_redeem_token(token_code: str):
        return redirect(url_for("checkout_queue", token=token_code.strip().upper()))

    @app.post("/checkout-queue/<token_code>/pay")
    def checkout_queue_pay(token_code: str):
        db = get_db()
        payment_method = request.form.get("payment_method", "cash").strip() or "cash"
        cashier_notes = request.form.get("cashier_notes", "").strip()

        try:
            invoice_id = redeem_checkout_session(db, token_code.strip().upper(), payment_method, cashier_notes)
        except InventoryError as error:
            flash(str(error), "error")
            return redirect(url_for("checkout_queue", token=token_code.strip().upper()))

        flash("Payment captured and token cleared from cashier queue.", "success")
        return redirect(url_for("invoice_detail", invoice_id=invoice_id))

    @app.get("/self-checkout/<slug>")
    def self_checkout(slug: str):
        db = get_db()
        store = get_store_by_slug(db, slug)
        if store is None:
            abort(404)

        return render_template(
            "self_checkout.html",
            storefront=store,
            products=list_public_products(db, slug),
        )

    @app.post("/self-checkout/<slug>/token")
    def create_self_checkout_token(slug: str):
        db = get_db()
        customer_name = request.form.get("customer_name", "").strip() or "Walk-in Customer"
        customer_phone = request.form.get("customer_phone", "").strip()
        notes = request.form.get("notes", "").strip()
        line_items = parse_line_items(request.form)

        try:
            token_code, _session_id = create_checkout_session(
                db,
                slug=slug,
                customer_name=customer_name,
                customer_phone=customer_phone,
                notes=notes,
                line_items=line_items,
            )
        except InventoryError as error:
            flash(str(error), "error")
            return redirect(url_for("self_checkout", slug=slug))

        return redirect(url_for("self_checkout_token", token_code=token_code))

    @app.get("/self-checkout/token/<token_code>")
    def self_checkout_token(token_code: str):
        db = get_db()
        session, items = get_checkout_session(db, token_code.strip().upper())
        if session is None:
            abort(404)

        cashier_scan_url = url_for("cashier_redeem_token", token_code=session["token_code"], _external=True)
        return render_template(
            "self_checkout_token.html",
            session=session,
            items=items,
            token_qr_svg=qr_svg(cashier_scan_url),
            cashier_scan_url=cashier_scan_url,
        )

    @app.get("/self-checkout/token/<token_code>/status")
    def self_checkout_token_status(token_code: str):
        session = get_checkout_session_by_token(get_db(), token_code.strip().upper())
        if session is None:
            abort(404)

        return jsonify(
            {
                "token": session["token_code"],
                "status": session["status"],
                "invoice_id": session["invoice_id"],
                "paid_at": session["paid_at"],
            }
        )

    @app.post("/sync-marketplace")
    def sync_catalog():
        db = get_db()
        published_count = sync_marketplace(db)
        flash(f"{published_count} products were published to the marketplace storefront.", "success")
        return redirect(url_for("dashboard"))

    @app.get("/marketplace-app")
    def marketplace_app():
        db = get_db()
        storefronts = list_marketplace_stores(db)
        return render_template("marketplace_mobile.html", storefronts=storefronts)

    @app.get("/marketplace-app/<slug>")
    def marketplace_mobile_storefront(slug: str):
        db = get_db()
        store = get_store_by_slug(db, slug)
        if store is None:
            abort(404)
        products = published_products(db, slug)
        return render_template("marketplace_mobile_store.html", storefront=store, products=products)

    @app.post("/marketplace-app/<slug>/token")
    def create_marketplace_app_token(slug: str):
        db = get_db()
        customer_name = request.form.get("customer_name", "").strip() or "Marketplace Customer"
        customer_phone = request.form.get("customer_phone", "").strip()
        notes = request.form.get("notes", "").strip()
        line_items = parse_line_items(request.form)

        try:
            token_code, _session_id = create_checkout_session(
                db,
                slug=slug,
                customer_name=customer_name,
                customer_phone=customer_phone,
                notes=notes,
                line_items=line_items,
            )
        except InventoryError as error:
            flash(str(error), "error")
            return redirect(url_for("marketplace_mobile_storefront", slug=slug))

        return redirect(url_for("self_checkout_token", token_code=token_code))

    @app.get("/marketplace/<slug>")
    def storefront(slug: str):
        db = get_db()
        store = get_store_by_slug(db, slug)
        if store is None:
            abort(404)
        products = published_products(db, slug)
        return render_template("storefront.html", storefront=store, products=products)

    @app.get("/api/storefront/<slug>")
    def storefront_api(slug: str):
        db = get_db()
        store = get_store_by_slug(db, slug)
        if store is None:
            abort(404)

        products = published_products(db, slug)
        return jsonify(
            {
                "store": {
                    "name": store["name"],
                    "slug": store["slug"],
                    "tagline": store["marketplace_tagline"],
                    "last_synced_at": store["last_synced_at"],
                },
                "items": [
                    {
                        "sku": product["sku"],
                        "name": product["name"],
                        "description": product["description"],
                        "category": product["category"],
                        "price_cents": product["price_cents"],
                        "stock_quantity": product["stock_quantity"],
                        "last_synced_at": product["last_synced_at"],
                    }
                    for product in products
                ],
            }
        )

    @app.get("/api/marketplace/stores")
    def marketplace_stores_api():
        return jsonify({"stores": list_marketplace_stores(get_db())})

    @app.get("/manifest.webmanifest")
    def manifest():
        return send_from_directory(app.static_folder, "manifest.webmanifest")

    @app.get("/service-worker.js")
    def service_worker():
        response = send_from_directory(app.static_folder, "service-worker.js")
        response.headers["Cache-Control"] = "no-cache"
        return response

    return app
