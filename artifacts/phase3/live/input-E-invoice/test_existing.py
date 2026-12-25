from service import submit

def test_invoice_existing():
    assert submit(*[[[12, 1, 0]]]) == 17
