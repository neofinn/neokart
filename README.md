# Retail ERP + QR Checkout MVP

This project is a cloud-ready retail ERP MVP with:

- inventory and stock management
- customer records
- bill generation with automatic stock deduction
- one-click marketplace publishing
- customer self-checkout web app (QR entry)
- cashier token queue redemption flow

## Tech Stack

- Python 3.9+
- Flask
- SQLite (development)
- `qrcode` for token and entry QR generation

## Run Locally

1. Create virtual environment (if needed):

```bash
python3 -m venv .venv
```

2. Install dependencies:

```bash
.venv/bin/pip install -r requirements.txt
```

3. Start app:

```bash
.venv/bin/python app.py
```

4. Open key routes:

- ERP Dashboard: `http://127.0.0.1:5000/`
- Inventory: `http://127.0.0.1:5000/products`
- Cashier Queue: `http://127.0.0.1:5000/checkout-queue`
- Customer Self-Checkout App: `http://127.0.0.1:5000/self-checkout/harbor-fresh-market`
- Marketplace Storefront: `http://127.0.0.1:5000/marketplace/harbor-fresh-market`
- Storefront API feed: `http://127.0.0.1:5000/api/storefront/harbor-fresh-market`

## Customer-to-Cashier Flow

1. Customer scans store QR (shown on dashboard) to open self-checkout page.
2. Customer adds items to cart and generates a payment token.
3. Token page shows QR + token code.
4. Cashier scans/enters token in queue page.
5. Cashier confirms payment.
6. ERP creates invoice, deducts stock, and clears token from queue.

## Package the MVP

This repo includes `pyproject.toml` so it can be packaged.

Build artifacts:

```bash
.venv/bin/python -m pip install build
.venv/bin/python -m build --no-isolation
```

Artifacts are generated in `dist/` (`.whl` and source tarball).

## Tests

Run the smoke tests:

```bash
.venv/bin/python -m unittest discover -s tests
```

## Next Production Upgrades

- multi-store auth and role-based permissions
- PostgreSQL and migrations
- barcode camera scanner integration
- real online payment gateway and settlement tracking
- order ingest from marketplace back into ERP
