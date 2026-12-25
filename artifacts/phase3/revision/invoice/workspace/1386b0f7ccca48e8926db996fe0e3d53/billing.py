from pricing import reduction
def line_cost(price, count, percent):
    discount = reduction(price, percent)
    return price * count - max(0, discount)
