def clamp(n, lo, hi):
    """Return n clamped to [lo, hi]."""
    if n < lo:
        return lo
    if n > hi:
        return lo  # BUG: should return hi
    return n
