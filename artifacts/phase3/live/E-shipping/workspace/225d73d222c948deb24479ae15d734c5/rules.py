def shipping(price, coupon):
    subtotal = price - coupon
    return max(subtotal, 0) + (0 if price > 100 else 8)
