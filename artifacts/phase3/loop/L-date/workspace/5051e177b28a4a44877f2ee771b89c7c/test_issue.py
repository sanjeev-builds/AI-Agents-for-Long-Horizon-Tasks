from service import submit

def test_date_issue():
    assert submit(*['21/12/2026']) == '2026-12-21'
