from decimal import Decimal


def fmt_qty(value):
    """1500.00 -> '1.500', 80.5 -> '80,5' (format Indonesia, tanpa nol desimal di belakang)."""
    text = f"{Decimal(value or 0):,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return text[:-3] if text.endswith(",00") else text
