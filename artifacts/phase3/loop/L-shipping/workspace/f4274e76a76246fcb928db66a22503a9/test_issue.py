from service import submit

def test_shipping_issue():
    assert submit(*[110, 20]) == 98
