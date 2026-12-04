from billing import apply_discount


def test_zero_discount_keeps_the_price():
    assert apply_discount(200, 0) == 200
