from service import submit

def test_date_existing():
    assert submit(*['01/01/2000']) == '2000-01-01'
