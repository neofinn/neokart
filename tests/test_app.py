import os
import tempfile
import unittest

from erp_marketplace import create_app
from erp_marketplace.db import get_db


class RetailErpTestCase(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.tempdir.name, "test.sqlite")
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test",
                "DATABASE": self.database_path,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.tempdir.cleanup()

    def test_dashboard_loads(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Inventory, billing, and QR checkout", response.data)

    def test_bill_generation_reduces_stock(self):
        with self.app.app_context():
            db = get_db()
            product = db.execute("SELECT id, stock_quantity FROM products WHERE sku = 'AR-1001'").fetchone()
            customer = db.execute("SELECT id FROM customers WHERE name = 'Walk-in Customer'").fetchone()
            original_stock = product["stock_quantity"]

        response = self.client.post(
            "/invoices/new",
            data={
                "customer_id": str(customer["id"]),
                "payment_method": "cash",
                "notes": "Smoke test bill",
                "product_id": [str(product["id"])],
                "quantity": ["2"],
            },
        )

        self.assertEqual(response.status_code, 302)

        with self.app.app_context():
            db = get_db()
            updated = db.execute("SELECT stock_quantity FROM products WHERE id = ?", (product["id"],)).fetchone()
            invoice = db.execute("SELECT invoice_number FROM invoices ORDER BY id DESC LIMIT 1").fetchone()

        self.assertEqual(updated["stock_quantity"], original_stock - 2)
        self.assertEqual(invoice["invoice_number"], "INV-00001")

    def test_marketplace_sync_exposes_feed(self):
        response = self.client.post("/sync-marketplace", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"products were published to the marketplace storefront", response.data)

        api_response = self.client.get("/api/storefront/harbor-fresh-market")
        payload = api_response.get_json()

        self.assertEqual(api_response.status_code, 200)
        self.assertEqual(payload["store"]["slug"], "harbor-fresh-market")
        self.assertGreaterEqual(len(payload["items"]), 1)

    def test_marketplace_app_lists_multiple_storefronts(self):
        response = self.client.get("/marketplace-app")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Harbor Fresh Market", response.data)
        self.assertIn(b"Sunset Bites Kitchen", response.data)
        self.assertIn(b"Green Basket Organics", response.data)

        api_response = self.client.get("/api/marketplace/stores")
        payload = api_response.get_json()

        self.assertEqual(api_response.status_code, 200)
        self.assertGreaterEqual(len(payload["stores"]), 3)

    def test_marketplace_app_cart_generates_cashier_token(self):
        with self.app.app_context():
            db = get_db()
            product = db.execute("SELECT id, stock_quantity FROM products WHERE sku = 'SB-1001'").fetchone()
            original_stock = product["stock_quantity"]

        response = self.client.post(
            "/marketplace-app/sunset-bites-kitchen/token",
            data={
                "customer_name": "Marketplace Shopper",
                "customer_phone": "+1 555 0144",
                "notes": "Pickup at counter",
                "product_id": [str(product["id"])],
                "quantity": ["2"],
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/self-checkout/token/Q-", response.headers["Location"])
        token_code = response.headers["Location"].rsplit("/", 1)[-1]

        with self.app.app_context():
            db = get_db()
            queued = db.execute(
                """
                SELECT checkout_sessions.status, stores.slug
                FROM checkout_sessions
                JOIN stores ON stores.id = checkout_sessions.store_id
                WHERE checkout_sessions.token_code = ?
                """,
                (token_code,),
            ).fetchone()
            stock_after_token = db.execute(
                "SELECT stock_quantity FROM products WHERE id = ?",
                (product["id"],),
            ).fetchone()["stock_quantity"]

        self.assertEqual(queued["status"], "queued")
        self.assertEqual(queued["slug"], "sunset-bites-kitchen")
        self.assertEqual(stock_after_token, original_stock)

    def test_self_checkout_rejects_cross_store_products(self):
        with self.app.app_context():
            db = get_db()
            foreign_product = db.execute(
                """
                SELECT products.id
                FROM products
                JOIN stores ON stores.id = products.store_id
                WHERE stores.slug = 'sunset-bites-kitchen'
                ORDER BY products.id
                LIMIT 1
                """
            ).fetchone()

        response = self.client.post(
            "/self-checkout/harbor-fresh-market/token",
            data={
                "customer_name": "Mismatch Shopper",
                "product_id": [str(foreign_product["id"])],
                "quantity": ["1"],
            },
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"belongs to another storefront", response.data)

    def test_self_checkout_token_redeem_flow(self):
        with self.app.app_context():
            db = get_db()
            product = db.execute("SELECT id, stock_quantity FROM products WHERE sku = 'FD-2201'").fetchone()
            original_stock = product["stock_quantity"]

        create_response = self.client.post(
            "/self-checkout/harbor-fresh-market/token",
            data={
                "customer_name": "Counter Shopper",
                "customer_phone": "+1 555 0100",
                "notes": "No onions",
                "product_id": [str(product["id"])],
                "quantity": ["3"],
            },
        )

        self.assertEqual(create_response.status_code, 302)
        location = create_response.headers["Location"]
        self.assertIn("/self-checkout/token/Q-", location)
        token_code = location.rsplit("/", 1)[-1]

        with self.app.app_context():
            db = get_db()
            queued = db.execute(
                "SELECT status, total_cents FROM checkout_sessions WHERE token_code = ?",
                (token_code,),
            ).fetchone()
            stock_after_token = db.execute(
                "SELECT stock_quantity FROM products WHERE id = ?",
                (product["id"],),
            ).fetchone()["stock_quantity"]

        self.assertEqual(queued["status"], "queued")
        self.assertEqual(stock_after_token, original_stock)

        pay_response = self.client.post(
            f"/checkout-queue/{token_code}/pay",
            data={"payment_method": "card", "cashier_notes": "Paid at till 2"},
        )
        self.assertEqual(pay_response.status_code, 302)
        self.assertIn("/invoices/", pay_response.headers["Location"])

        with self.app.app_context():
            db = get_db()
            paid = db.execute(
                "SELECT status, invoice_id FROM checkout_sessions WHERE token_code = ?",
                (token_code,),
            ).fetchone()
            stock_after_payment = db.execute(
                "SELECT stock_quantity FROM products WHERE id = ?",
                (product["id"],),
            ).fetchone()["stock_quantity"]

        self.assertEqual(paid["status"], "paid")
        self.assertIsNotNone(paid["invoice_id"])
        self.assertEqual(stock_after_payment, original_stock - 3)

        status_response = self.client.get(f"/self-checkout/token/{token_code}/status")
        status_payload = status_response.get_json()

        self.assertEqual(status_response.status_code, 200)
        self.assertEqual(status_payload["status"], "paid")


if __name__ == "__main__":
    unittest.main()
