def shipping(price, coupon):
    subtotal = max(price - coupon, 0)
    return subtotal + (0 if subtotal >= 100 else 8)
