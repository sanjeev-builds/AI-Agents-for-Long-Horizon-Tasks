def shipping(price, coupon):
    subtotal = price - coupon
    return subtotal + (0 if price > 100 else 8)
