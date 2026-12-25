from pricing import reduction
def line_cost(price, count, percent):
    return price - reduction(price, percent)
