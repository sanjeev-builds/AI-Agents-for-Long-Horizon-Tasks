from amount import cents
def refunded(rows):
    return sum(cents(x) for x in rows if x[0] == 'refund')
