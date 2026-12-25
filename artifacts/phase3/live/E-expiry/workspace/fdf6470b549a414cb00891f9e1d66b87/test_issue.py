from service import submit

def test_expiry_issue():
    assert submit(*[40, 40]) == False
