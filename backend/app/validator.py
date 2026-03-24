import re
from datetime import datetime


def parse_date(value):
    if not value:
        return None

    # Accept ISO and common OCR numeric formats
    for fmt in (
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%m-%d-%Y",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%Y/%m/%d",
        "%d.%m.%Y",
        "%m.%d.%Y",
        "%Y.%m.%d",
    ):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except:
            continue
    return None


def parse_amount(value):
    if not value:
        return None

    value = value.replace(",", "")
    value = re.sub(r"[^0-9.]", "", value)

    try:
        return float(value)
    except:
        return None


def validate(data):
    errors = []

    # Name
    if not data.get("name"):
        errors.append("Name is required")

    # Date (if present)
    if data.get("date"):
        if not parse_date(str(data["date"])):
            errors.append("Invalid date format")

    # Amount (if present)
    if data.get("amount"):
        if parse_amount(str(data["amount"])) is None:
            errors.append("Invalid amount")

    # Invoice ID (basic sanity)
    if data.get("invoice_id"):
        inv = str(data["invoice_id"]).strip()
        if len(inv) > 64:
            errors.append("Invalid invoice ID")

    return errors
