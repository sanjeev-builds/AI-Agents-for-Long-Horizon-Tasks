from service import submit

def test_shipping_existing():
    assert submit(*[50, 0]) == 58
