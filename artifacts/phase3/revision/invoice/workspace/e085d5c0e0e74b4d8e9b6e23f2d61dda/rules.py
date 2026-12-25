from billing import line_cost
from dispatch import fee
def invoice(rows):
    return sum(line_cost(*r) for r in rows if r[1] > 0) + fee(rows)
