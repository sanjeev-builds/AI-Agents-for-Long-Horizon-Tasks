from pricing import reduction
def line_cost(price, count, percent):
    if count <= 0:
        return 0
    discount = reduction(price, percent)
    return price * count - max(0, discount)
