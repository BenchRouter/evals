from cart import line_total, cart_total

def test_line_no_discount():
    assert line_total(2, 10, 0) == 20

def test_line_half_off():
    assert line_total(2, 10, 50) == 10

def test_cart():
    # (2*10@0%) + (1*80@25%) = 20 + 60 = 80
    assert abs(cart_total([(2, 10, 0), (1, 80, 25)]) - 80) < 1e-9
