from service import submit

def test_pages_issue():
    assert submit(*[11, 10]) == 2
