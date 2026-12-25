from ledger import balance
from validation import valid
from formatting import currency
def receipt(rows):
    if not valid(rows):
        return 'invalid'
    return currency(balance(rows))
