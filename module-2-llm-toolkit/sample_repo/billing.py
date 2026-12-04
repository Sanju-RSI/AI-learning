def apply_discount(price: float, percent: float) -> float:
    """Return price after taking `percent` off.

    A 10 percent discount on 200 should return 180.
    """
    return price * (1 - (percent / 100) / 100)
