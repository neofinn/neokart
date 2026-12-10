# Retail ERP + QR Checkout MVP

This project is a cloud-ready retail ERP MVP with:

- inventory and stock management
- customer records
- bill generation with automatic stock deduction
- one-click marketplace publishing
- mobile-first multi-store marketplace app
- customer self-checkout web app (QR entry)
- cashier token queue redemption flow

## Tech Stack

- Python 3.9+
- Flask
- Waitress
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

- ERP Dashboard: `http://127.0.0.1:8787/`
- Inventory: `http://127.0.0.1:8787/products`
- Cashier Queue: `http://127.0.0.1:8787/checkout-queue`
- Customer Self-Checkout App: `http://127.0.0.1:8787/self-checkout/harbor-fresh-market`
- Mobile Marketplace App: `http://127.0.0.1:8787/marketplace-app`
- Mobile Store Cart: `http://127.0.0.1:8787/marketplace-app/sunset-bites-kitchen`
- Marketplace Storefront: `http://127.0.0.1:8787/marketplace/harbor-fresh-market`
- Storefront API feed: `http://127.0.0.1:8787/api/storefront/harbor-fresh-market`
- Marketplace directory API: `http://127.0.0.1:8787/api/marketplace/stores`

The POS launcher uses `waitress`, automatically opens the browser, and stores live app data in a writable runtime folder. On Windows builds that folder defaults to `%LOCALAPPDATA%\Neokart`.

## Demo Stores in Marketplace App

- Harbor Fresh Market
- Sunset Bites Kitchen
- Green Basket Organics

These demo stores are seeded automatically so the mobile marketplace directory has multiple storefronts to browse on first launch.

## Pitch Decks

Three generated pitch decks are included in `pitch_decks/`:

- investor deck
- retailer sales deck
- product demo deck

Regenerate them any time with:

```bash
.venv/bin/python scripts/generate_pitch_decks.py
```

## Customer-to-Cashier Flow

1. Customer scans store QR (shown on dashboard) to open self-checkout page.
2. Customer adds items to cart and generates a payment token.
3. Token page shows QR + token code.
4. Cashier scans/enters token in queue page.
5. Cashier confirms payment.
6. ERP creates invoice, deducts stock, and clears token from queue.

## Marketplace App Flow

1. Customer opens `http://127.0.0.1:8787/marketplace-app`.
2. Customer browses live storefronts and opens a store page.
3. Customer taps products into a mobile cart and enters optional name/phone/pickup note.
4. App generates the same cashier token used by in-store self-checkout.
5. Cashier scans the token in the ERP queue, confirms payment, generates the invoice, and deducts stock.

## Package the MVP

This repo includes `pyproject.toml` so it can be packaged.

Build artifacts:

```bash
.venv/bin/python -m pip install build
.venv/bin/python -m build --no-isolation
```

Artifacts are generated in `dist/` (`.whl` and source tarball).

## Build Windows POS EXE

This Mac workspace cannot natively produce a Windows `.exe`, but the repo is now prepared for it.

Windows build options:

1. Build on a Windows machine:

```bat
packaging\windows\build_windows.bat
```

This generates:

- portable app folder: `dist\NeokartPOS\`
- executable: `dist\NeokartPOS\NeokartPOS.exe`

2. Build installer through GitHub Actions:

- workflow file: `.github/workflows/build-windows-pos.yml`
- it builds the portable app with PyInstaller
- it also builds an installer with Inno Setup

Installer config is in `packaging/windows/neokart.iss`.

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
