"""Discount helpers."""

def apply_percent(amount, pct):
    """Return amount after percentage discount. pct is 0-100."""
    # BUG: subtracts pct as absolute dollars instead of percent
    return amount - pct
