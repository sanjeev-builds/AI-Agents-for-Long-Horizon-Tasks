def reduction(amount, percent):
    return max(0, min(amount * percent // 100, amount - 1))
