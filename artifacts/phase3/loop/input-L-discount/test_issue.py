from service import submit

def test_discount_issue():
    assert submit(*[200, 10]) == 180
