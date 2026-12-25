from service import submit

def test_invoice_issue():
    assert submit(*[[[50, 3, 20]]]) == 125
