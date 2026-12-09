from pricing import line_total

def test_no_discount():
    assert line_total(2, 10, 0) == 20

def test_half_off():
    assert line_total(2, 10, 50) == 10

def test_full():
    assert abs(line_total(1, 80, 25) - 60) < 1e-9
