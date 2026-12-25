from amount import cents
def sold(rows):
    return sum(cents(x) for x in rows if x[0] == 'sale')
