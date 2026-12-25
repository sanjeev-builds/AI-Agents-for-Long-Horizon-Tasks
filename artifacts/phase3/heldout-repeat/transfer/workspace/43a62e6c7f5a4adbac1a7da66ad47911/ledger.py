from sales import sold
from returns import refunded
def balance(rows):
    return sold(rows) - refunded(rows)
