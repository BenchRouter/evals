"""Simple pricing helpers."""

def line_total(qty, unit_price, discount_pct=0):
    """Return total after percentage discount.

    discount_pct is 0-100.
    """
    # BUG: applies discount as multiplier incorrectly (uses + instead of scaling)
    return qty * unit_price + (1 - discount_pct / 100)
