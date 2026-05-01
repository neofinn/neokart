from datetime import date
from pathlib import Path
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "pitch_decks"
TODAY = date.today().strftime("%B %d, %Y")

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_marketplace.db import SEED_STORES

NAVY = RGBColor(19, 35, 59)
DEEP = RGBColor(10, 23, 39)
PAPER = RGBColor(250, 244, 234)
WARM = RGBColor(223, 108, 44)
GREEN = RGBColor(31, 122, 90)
SLATE = RGBColor(65, 84, 105)
WHITE = RGBColor(255, 255, 255)


def new_presentation():
    presentation = Presentation()
    presentation.slide_width = Inches(13.333)
    presentation.slide_height = Inches(7.5)
    return presentation


def set_background(slide, color):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color


def add_textbox(
    slide,
    left,
    top,
    width,
    height,
    text,
    font_size,
    color,
    bold=False,
    font_name="Avenir Next",
    align=PP_ALIGN.LEFT,
):
    text_box = slide.shapes.add_textbox(left, top, width, height)
    frame = text_box.text_frame
    frame.clear()
    paragraph = frame.paragraphs[0]
    paragraph.text = text
    paragraph.alignment = align
    run = paragraph.runs[0]
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = font_name
    return text_box


def add_header(slide, eyebrow, title, subtitle, dark=False):
    text_color = PAPER if dark else NAVY
    muted_color = WHITE if dark else SLATE
    accent = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.RECTANGLE, Inches(0.7), Inches(0.55), Inches(1.1), Inches(0.08))
    accent.fill.solid()
    accent.fill.fore_color.rgb = WARM
    accent.line.fill.background()
    add_textbox(slide, Inches(0.7), Inches(0.7), Inches(3.2), Inches(0.3), eyebrow, 12, WARM, bold=True)
    add_textbox(slide, Inches(0.7), Inches(1.05), Inches(8.5), Inches(0.9), title, 28, text_color, bold=True, font_name="Iowan Old Style")
    add_textbox(slide, Inches(0.7), Inches(1.9), Inches(8.9), Inches(0.8), subtitle, 15, muted_color)


def add_footer(slide, label):
    add_textbox(slide, Inches(10.8), Inches(7.0), Inches(1.7), Inches(0.25), label, 9, SLATE, align=PP_ALIGN.RIGHT)


def add_bullet_slide(prs, eyebrow, title, subtitle, bullets, highlight_title, highlight_lines, dark=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide, DEEP if dark else PAPER)
    add_header(slide, eyebrow, title, subtitle, dark=dark)

    bullet_box = slide.shapes.add_textbox(Inches(0.8), Inches(2.55), Inches(7.1), Inches(3.9))
    frame = bullet_box.text_frame
    frame.clear()
    for index, bullet in enumerate(bullets):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = bullet
        paragraph.level = 0
        paragraph.space_after = Pt(14)
        paragraph.font.size = Pt(20)
        paragraph.font.name = "Avenir Next"
        paragraph.font.color.rgb = PAPER if dark else NAVY

    card = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, Inches(8.35), Inches(2.45), Inches(4.1), Inches(3.9))
    card.fill.solid()
    card.fill.fore_color.rgb = NAVY if not dark else RGBColor(23, 45, 74)
    card.line.color.rgb = WARM
    add_textbox(slide, Inches(8.7), Inches(2.75), Inches(3.2), Inches(0.45), highlight_title, 18, PAPER, bold=True)

    highlight_box = slide.shapes.add_textbox(Inches(8.7), Inches(3.25), Inches(3.0), Inches(2.7))
    highlight_frame = highlight_box.text_frame
    highlight_frame.clear()
    for index, line in enumerate(highlight_lines):
        paragraph = highlight_frame.paragraphs[0] if index == 0 else highlight_frame.add_paragraph()
        paragraph.text = line
        paragraph.level = 0
        paragraph.space_after = Pt(10)
        paragraph.font.size = Pt(15)
        paragraph.font.name = "Avenir Next"
        paragraph.font.color.rgb = PAPER

    add_footer(slide, "Neokart")
    return slide


def add_metric_slide(prs, eyebrow, title, subtitle, metrics, body_lines):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide, PAPER)
    add_header(slide, eyebrow, title, subtitle)

    left = Inches(0.8)
    top = Inches(2.6)
    card_width = Inches(2.0)
    spacing = Inches(0.25)
    for label, value in metrics:
        card = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, left, top, card_width, Inches(1.45))
        card.fill.solid()
        card.fill.fore_color.rgb = WHITE
        card.line.color.rgb = RGBColor(228, 220, 207)
        add_textbox(slide, left + Inches(0.2), top + Inches(0.18), Inches(1.5), Inches(0.35), label, 11, SLATE, bold=True)
        add_textbox(slide, left + Inches(0.2), top + Inches(0.52), Inches(1.55), Inches(0.55), value, 22, NAVY, bold=True, font_name="Iowan Old Style")
        left += card_width + spacing

    body_box = slide.shapes.add_textbox(Inches(0.8), Inches(4.45), Inches(11.3), Inches(2.0))
    body_frame = body_box.text_frame
    body_frame.clear()
    for index, line in enumerate(body_lines):
        paragraph = body_frame.paragraphs[0] if index == 0 else body_frame.add_paragraph()
        paragraph.text = line
        paragraph.space_after = Pt(12)
        paragraph.font.size = Pt(18)
        paragraph.font.name = "Avenir Next"
        paragraph.font.color.rgb = NAVY

    add_footer(slide, "Neokart")
    return slide


def add_flow_slide(prs, eyebrow, title, subtitle, steps):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide, DEEP)
    add_header(slide, eyebrow, title, subtitle, dark=True)

    left = Inches(0.75)
    for index, step in enumerate(steps, start=1):
        card = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, left, Inches(2.9), Inches(2.45), Inches(2.7))
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor(23, 45, 74)
        card.line.color.rgb = WARM if index % 2 else GREEN
        add_textbox(slide, left + Inches(0.2), Inches(3.15), Inches(0.45), Inches(0.32), str(index), 13, WARM, bold=True)
        add_textbox(slide, left + Inches(0.2), Inches(3.48), Inches(2.0), Inches(0.45), step["title"], 17, PAPER, bold=True)
        add_textbox(slide, left + Inches(0.2), Inches(4.0), Inches(2.0), Inches(1.2), step["body"], 13, PAPER)
        left += Inches(2.65)

    add_footer(slide, "Neokart")
    return slide


def add_title_slide(prs, eyebrow, title, subtitle, right_lines):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide, DEEP)
    add_textbox(slide, Inches(0.8), Inches(0.85), Inches(3.0), Inches(0.3), eyebrow, 12, WARM, bold=True)
    add_textbox(slide, Inches(0.8), Inches(1.35), Inches(6.7), Inches(1.25), title, 30, PAPER, bold=True, font_name="Iowan Old Style")
    add_textbox(slide, Inches(0.8), Inches(2.65), Inches(6.6), Inches(1.1), subtitle, 17, WHITE)

    card = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, Inches(8.1), Inches(1.15), Inches(4.35), Inches(4.65))
    card.fill.solid()
    card.fill.fore_color.rgb = RGBColor(23, 45, 74)
    card.line.color.rgb = WARM
    add_textbox(slide, Inches(8.45), Inches(1.55), Inches(2.8), Inches(0.4), TODAY, 11, PAPER, bold=True)

    text_box = slide.shapes.add_textbox(Inches(8.45), Inches(2.05), Inches(3.2), Inches(3.1))
    frame = text_box.text_frame
    frame.clear()
    for index, line in enumerate(right_lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = line
        paragraph.space_after = Pt(14)
        paragraph.font.size = Pt(18)
        paragraph.font.name = "Avenir Next"
        paragraph.font.color.rgb = PAPER

    add_footer(slide, "Neokart")
    return slide


def build_investor_deck():
    prs = new_presentation()
    store_names = ", ".join(store["name"] for store in SEED_STORES)
    add_title_slide(
        prs,
        "Investor Pitch",
        "Neokart",
        "Cloud ERP + storefront publishing + cashier-linked self-checkout for modern neighborhood retailers.",
        [
            "Retail ops and marketplace distribution in one stack",
            "Built for stores that still run inventory, billing, and online updates manually",
            "Demo marketplace seeded with: " + store_names,
        ],
    )
    add_bullet_slide(
        prs,
        "Problem",
        "Independent retailers still operate in disconnected tools.",
        "Inventory lives at the counter, online menus go stale, and checkout lines create lost conversion.",
        [
            "Small retailers update shelves, bills, and online listings in separate systems.",
            "Every manual catalog update causes stock mismatches, cancelled orders, and customer distrust.",
            "Walk-in shoppers want faster checkout without replacing the cashier workflow entirely.",
        ],
        "What breaks today",
        [
            "Inventory mismatch across offline and online",
            "Slow cashier lines during rush hours",
            "No simple path to a marketplace presence",
        ],
    )
    add_bullet_slide(
        prs,
        "Solution",
        "Neokart turns one inventory source into ERP, storefront, and customer checkout experiences.",
        "Retailers run stock, customer records, billing, and marketplace publishing from one system.",
        [
            "ERP handles stock, invoices, sync events, and cashier queue management.",
            "One click publishes the live inventory into an online storefront and marketplace app feed.",
            "Customers can scan a QR code in-store, build a cart on web, and hand off a token to cashier for final payment.",
        ],
        "Why it wins",
        [
            "No rip-and-replace for the store team",
            "Fast MVP deployment on POS hardware",
            "Consumer and retailer flows share the same source of truth",
        ],
    )
    add_flow_slide(
        prs,
        "Workflow",
        "One system from aisle to checkout to marketplace",
        "The product narrative is simple enough for retail ops teams and powerful enough for operators scaling multiple storefronts.",
        [
            {"title": "Stock enters ERP", "body": "Store adds or updates SKUs, counts, pricing, and publish flags."},
            {"title": "Catalog syncs live", "body": "Published SKUs appear in storefront APIs and the mobile marketplace directory."},
            {"title": "Customer self-checks out", "body": "QR opens a cart experience, token is generated, and no stock is deducted yet."},
            {"title": "Cashier closes payment", "body": "Cashier scans token, collects payment, creates invoice, and clears the queue."},
        ],
    )
    add_metric_slide(
        prs,
        "Business Model",
        "SaaS wedge with transaction-layer upside",
        "Neokart starts as retail infrastructure and expands into marketplace services.",
        [
            ("Subscription", "Monthly"),
            ("Setup", "Per store"),
            ("Marketplace", "Take rate"),
            ("POS Install", "One-time"),
            ("Upsell", "Analytics"),
        ],
        [
            "Base plan covers ERP, inventory, customer records, and storefront publishing.",
            "Premium plans layer in multi-store controls, hosted cloud database, and advanced reporting.",
            "Marketplace and payment services add transaction revenue after merchant adoption.",
        ],
    )
    add_bullet_slide(
        prs,
        "Go To Market",
        "Start with underserved neighborhood retailers who need a faster digital layer without enterprise complexity.",
        "The early wedge is grocery, prepared food, and specialty pantry stores with repeat local customers.",
        [
            "Land through store owners using manual spreadsheets, WhatsApp ordering, or fragmented POS tools.",
            "Sell a combined value proposition: faster billing, online presence, and better rush-hour throughput.",
            "Use vertical templates and installation playbooks for grocery, meals, and specialty retail.",
        ],
        "Early ICP",
        [
            "Single-store and 2-10 location retailers",
            "High-frequency repeat customers",
            "Operators already doing phone or DM orders",
        ],
    )
    add_bullet_slide(
        prs,
        "Why Now",
        "Local commerce expectations changed, but SMB retail tooling is still fragmented.",
        "Consumers expect fast digital browsing and pickup flow while store teams still need cashier-controlled payment.",
        [
            "Merchants want DoorDash-style discovery without losing store-level control over stock.",
            "QR-assisted workflows lower training burden compared with full kiosk or app rebuilds.",
            "Cloud-native back office plus installable web experience makes deployment feasible for lean teams.",
        ],
        "Timing tailwinds",
        [
            "Mobile ordering habits are now mainstream",
            "Retailers are adopting lightweight cloud tools",
            "Neighborhood fulfillment remains local and fragmented",
        ],
    )
    add_bullet_slide(
        prs,
        "Roadmap",
        "The MVP is already strong enough for pilot conversations.",
        "Next development adds the layers needed for broader rollout and monetization.",
        [
            "Hosted PostgreSQL, authentication, and role controls for multi-store production use.",
            "Integrated payment flows, order dispatch, and marketplace order intake back into ERP.",
            "Native barcode camera support, analytics, and merchant onboarding workflows.",
        ],
        "Pilot milestones",
        [
            "Deploy in-store POS installer",
            "Validate checkout token flow",
            "Measure repeat marketplace usage",
        ],
    )
    add_bullet_slide(
        prs,
        "The Ask",
        "Use the current MVP to win pilot merchants and accelerate the production platform.",
        "Funding goes toward cloud infrastructure, merchant onboarding, payments, and marketplace operations.",
        [
            "Pilot 5-10 retailers and capture day-one operational feedback.",
            "Turn the mobile marketplace shell into a hosted multi-merchant customer experience.",
            "Harden the Windows POS installer and deployment workflow for store rollout.",
        ],
        "Outcome",
        [
            "Short path from demo to paid pilot",
            "Defensible ERP plus marketplace stack",
            "Clear expansion from software to transaction revenue",
        ],
    )
    return prs


def build_retailer_deck():
    prs = new_presentation()
    add_title_slide(
        prs,
        "Retailer Sales Deck",
        "Neokart for Retailers",
        "Run inventory, billing, self-checkout, and your online storefront from one place.",
        [
            "Built for grocery, prepared food, pantry, and neighborhood retail",
            "One-click catalog publishing into a marketplace view",
            "Cashier stays in control of final payment",
        ],
    )
    add_bullet_slide(
        prs,
        "Pain Points",
        "Most stores are losing time on manual stock updates and checkout coordination.",
        "Teams juggle shelf counts, customer billing, and online menu changes in separate places.",
        [
            "Staff re-enter the same product information for in-store billing and online orders.",
            "Out-of-date online menus lead to frustrated customers and wasted cashier time.",
            "Walk-in lines get longer during rush periods when every basket needs manual entry.",
        ],
        "Store reality",
        [
            "Manual item updates",
            "No unified customer queue",
            "Online catalog drift",
        ],
    )
    add_flow_slide(
        prs,
        "Day-to-Day Ops",
        "The retailer workflow is built to feel familiar.",
        "Neokart keeps the store team's source of truth inside the ERP while adding new customer-facing channels.",
        [
            {"title": "Update inventory", "body": "Add SKUs, adjust counts, flag low stock, and publish only what should be sold online."},
            {"title": "Generate bills", "body": "Cashier can create normal walk-in invoices directly from the ERP at any time."},
            {"title": "Sync marketplace", "body": "One click refreshes the live storefront feed and published customer catalog."},
            {"title": "Redeem customer tokens", "body": "Cashier scans a queued token, takes payment, and closes the transaction cleanly."},
        ],
    )
    add_bullet_slide(
        prs,
        "Customer Self-Checkout",
        "Customers can build a cart before reaching the counter, without bypassing the cashier.",
        "This is ideal for busy aisles, prepared food pickup, and walk-in repeat shoppers.",
        [
            "A store QR code opens the self-checkout web page on the customer's phone.",
            "The customer scans or selects products and generates a payment token.",
            "The cashier scans the token, accepts payment at the counter, and the ERP creates the final invoice.",
        ],
        "Result",
        [
            "Faster lines",
            "Less manual product lookup",
            "Cashier-approved payment handoff",
        ],
    )
    add_bullet_slide(
        prs,
        "Marketplace Publishing",
        "Your store can show up in a multi-store marketplace experience without maintaining a second catalog.",
        "The same product data used for invoices powers consumer browsing and store discovery.",
        [
            "Published items appear in your branded storefront and the broader marketplace app feed.",
            "Customers can browse different storefronts like a local commerce app.",
            "The API feed can later plug into partner channels or a larger marketplace backend.",
        ],
        "Included in MVP",
        [
            "Multiple storefront directory",
            "Per-store live catalog pages",
            "JSON storefront feed",
        ],
    )
    add_metric_slide(
        prs,
        "ROI Story",
        "Neokart saves staff time while opening a new digital sales surface.",
        "Even before advanced analytics, the operating gains are easy for a store owner to understand.",
        [
            ("Inventory", "1 source"),
            ("Billing", "Faster"),
            ("Queues", "Shorter"),
            ("Catalog", "Live"),
            ("Rollout", "POS-ready"),
        ],
        [
            "Store staff stop maintaining separate shelf, invoice, and online catalogs.",
            "Rush-hour shoppers can prepare their baskets before they reach the cashier.",
            "Management gets cleaner records for products, customers, sync activity, and invoices.",
        ],
    )
    add_bullet_slide(
        prs,
        "Installation",
        "The MVP is prepared for Windows POS packaging and lightweight in-store deployment.",
        "That makes it a practical pilot for retailers who want a quick local setup first.",
        [
            "Run locally today with a packaged POS launcher and Windows build workflow.",
            "Store data can later move from local SQLite to managed cloud infrastructure.",
            "The install path is designed to keep training simple for front-line staff.",
        ],
        "Rollout plan",
        [
            "Install on one counter device",
            "Print QR for self-checkout entry",
            "Train cashier in under an hour",
        ],
    )
    add_bullet_slide(
        prs,
        "Onboarding",
        "Retailers can start with core operations and grow into digital commerce when ready.",
        "The product is intentionally modular, so the store can adopt only the parts it needs first.",
        [
            "Phase 1: inventory, customer records, and bill generation.",
            "Phase 2: one-click marketplace publishing and consumer storefront launch.",
            "Phase 3: QR self-checkout, cashier queue, and multi-store rollout.",
        ],
        "Best fit",
        [
            "Neighborhood grocery",
            "Ready-meal counters",
            "Specialty food retail",
        ],
    )
    return prs


def build_demo_deck():
    prs = new_presentation()
    live_examples = [store["name"] for store in SEED_STORES]
    add_title_slide(
        prs,
        "Product Demo Deck",
        "Neokart MVP Walkthrough",
        "A step-by-step demo showing the retailer ERP, customer self-checkout, cashier redemption, and the mobile marketplace app.",
        [
            "Demo storefronts: " + ", ".join(live_examples),
            "Retailer back office plus consumer marketplace in one repo",
            "Prepared for Windows POS packaging",
        ],
    )
    add_bullet_slide(
        prs,
        "Demo Entry",
        "The dashboard is the operating center for the retailer.",
        "It surfaces low stock, recent invoices, live checkout queue, and the QR entry point for customer self-checkout.",
        [
            "Retailer lands on a metrics dashboard with inventory health and cashier activity.",
            "A printable QR code drives customers straight into the store's checkout page.",
            "Marketplace sync state is visible from the same home screen.",
        ],
        "Show on screen",
        [
            "Dashboard KPIs",
            "QR for customer entry",
            "Recent bills and queue",
        ],
    )
    add_bullet_slide(
        prs,
        "Inventory + Publishing",
        "The inventory page does double duty: store ops and customer catalog management.",
        "A retailer decides which SKUs stay internal and which go live in the marketplace.",
        [
            "Add new products, update stock levels, and flag reorder thresholds.",
            "Toggle marketplace visibility per SKU.",
            "Run one sync action to refresh the public catalog from live inventory.",
        ],
        "Demo moment",
        [
            "Add SKU",
            "Adjust quantity",
            "Publish and sync",
        ],
    )
    add_flow_slide(
        prs,
        "Customer Journey",
        "What happens after a customer scans the in-store QR code",
        "This flow mirrors a lightweight assisted-checkout experience rather than fully unattended payment.",
        [
            {"title": "Open web cart", "body": "Customer sees a mobile-friendly store page with live products and scanner input."},
            {"title": "Build basket", "body": "Customer adds items and generates a token with tax and total already calculated."},
            {"title": "Show token", "body": "Token page displays QR code and status while waiting for payment."},
            {"title": "Cashier redeems", "body": "Counter scan creates the invoice and clears the queue after payment."},
        ],
    )
    add_bullet_slide(
        prs,
        "Cashier Queue",
        "The cashier flow keeps final payment and inventory deduction under store control.",
        "That makes the system practical for retailers who are not ready for full self-pay checkout.",
        [
            "Queued tokens appear in the ERP with item count and customer details.",
            "Cashier can scan a QR or type the token code to pull up the basket.",
            "Payment confirmation automatically creates the final invoice and deducts inventory.",
        ],
        "Why it matters",
        [
            "Prevents unpaid stock deduction",
            "Simple cashier training",
            "Clear audit trail in ERP",
        ],
    )
    add_bullet_slide(
        prs,
        "Marketplace App",
        "The new mobile marketplace directory presents multiple storefronts in a DoorDash-style browsing pattern.",
        "Customers can browse stores, open a live store page, or jump directly into self-checkout.",
        [
            "Multi-store cards show live catalogs, product counts, and service labels.",
            "Search filters storefronts on the fly inside the mobile web app shell.",
            "The app is installable as a PWA-style experience with manifest and service worker support.",
        ],
        "Demo stores",
        live_examples,
    )
    add_bullet_slide(
        prs,
        "API + Packaging",
        "The MVP already exposes a developer-friendly foundation for expansion.",
        "That matters when the next phase adds hosted marketplace services and native integrations.",
        [
            "Storefront JSON feed is available for each merchant catalog.",
            "Marketplace directory API can power future native mobile or partner frontends.",
            "Windows POS packaging is prepared with PyInstaller and installer configuration.",
        ],
        "Ready next",
        [
            "Hosted cloud database",
            "Auth and multi-role controls",
            "Payments and order dispatch",
        ],
    )
    add_bullet_slide(
        prs,
        "Close",
        "Neokart is already a demoable MVP with both retailer and customer surfaces.",
        "The next step is choosing whether to push hardest on pilot merchants, investor outreach, or marketplace rollout.",
        [
            "Use the retailer sales deck to pitch stores.",
            "Use the investor deck to frame the category and revenue story.",
            "Use this product demo deck during live walkthroughs and pilot discussions.",
        ],
        "Files generated",
        [
            "Investor deck",
            "Retailer sales deck",
            "Product demo deck",
        ],
    )
    return prs


def save_deck(filename, presentation):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    presentation.save(OUTPUT_DIR / filename)


def write_readme():
    lines = [
        "# Neokart Pitch Decks",
        "",
        f"Generated on {TODAY}.",
        "",
        "- `Neokart_Investor_Deck.pptx`: investor narrative around the problem, solution, business model, roadmap, and ask.",
        "- `Neokart_Retailer_Sales_Deck.pptx`: merchant-facing sales story focused on ROI, deployment, and operations.",
        "- `Neokart_Product_Demo_Deck.pptx`: live walkthrough companion for the ERP, self-checkout, cashier queue, and mobile marketplace app.",
        "",
        "Regenerate all decks with:",
        "",
        "```bash",
        ".venv/bin/python scripts/generate_pitch_decks.py",
        "```",
    ]
    (OUTPUT_DIR / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    save_deck("Neokart_Investor_Deck.pptx", build_investor_deck())
    save_deck("Neokart_Retailer_Sales_Deck.pptx", build_retailer_deck())
    save_deck("Neokart_Product_Demo_Deck.pptx", build_demo_deck())
    write_readme()


if __name__ == "__main__":
    main()
