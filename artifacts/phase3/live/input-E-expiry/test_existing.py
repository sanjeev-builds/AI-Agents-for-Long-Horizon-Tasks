from service import submit

def test_expiry_existing():
    assert submit(*[39, 40]) == True
