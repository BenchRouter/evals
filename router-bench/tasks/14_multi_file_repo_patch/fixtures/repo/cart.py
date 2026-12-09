"""Shopping cart totals."""
from discount import apply_percent

def line_total(qty, unit_price, discount_pct=0):
    """qty * unit_price then apply percent discount."""
    # BUG: off-by-one on qty
    subtotal = (qty + 1) * unit_price
    return apply_percent(subtotal, discount_pct)

def cart_total(lines):
    """Sum line totals. Each line is (qty, unit_price, discount_pct)."""
    return sum(line_total(q, p, d) for q, p, d in lines)
