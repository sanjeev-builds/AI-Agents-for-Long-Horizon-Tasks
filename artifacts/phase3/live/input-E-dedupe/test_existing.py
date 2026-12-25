from service import submit

def test_dedupe_existing():
    assert submit(*[['x']]) == ['x']
