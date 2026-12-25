from service import submit

def test_dedupe_issue():
    assert submit(*[['b', 'B', 'a']]) == ['b', 'a']
