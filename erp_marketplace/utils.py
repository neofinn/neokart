import re
from datetime import datetime
from io import BytesIO

import qrcode
from qrcode.image.svg import SvgPathImage


def utc_now() -> str:
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")


def slugify(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return normalized or "retail-store"


def money_to_cents(value: str) -> int:
    try:
        return int(round(float(value or 0) * 100))
    except (TypeError, ValueError):
        return 0


def format_currency(cents: int) -> str:
    return f"${(cents or 0) / 100:,.2f}"


def format_datetime(value: str) -> str:
    if not value:
        return "Not synced yet"
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return value
    return parsed.strftime("%b %d, %Y %I:%M %p")


def safe_int(value, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def build_invoice_number(sequence: int) -> str:
    return f"INV-{sequence:05d}"


def build_checkout_token(sequence: int) -> str:
    return f"Q-{sequence:06d}"


def qr_svg(payload: str) -> str:
    image = qrcode.make(payload, image_factory=SvgPathImage, box_size=10, border=3)
    buffer = BytesIO()
    image.save(buffer)
    return buffer.getvalue().decode("utf-8")
