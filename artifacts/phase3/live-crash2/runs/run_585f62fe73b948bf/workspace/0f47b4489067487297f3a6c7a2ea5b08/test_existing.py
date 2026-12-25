from service import submit

def test_discount_existing():
    assert submit(*[50, 0]) == 50
