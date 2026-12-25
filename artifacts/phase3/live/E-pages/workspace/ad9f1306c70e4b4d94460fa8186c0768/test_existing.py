from service import submit

def test_pages_existing():
    assert submit(*[20, 10]) == 2
