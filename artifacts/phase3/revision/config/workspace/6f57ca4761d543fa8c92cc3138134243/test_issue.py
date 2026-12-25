from service import submit

def test_config_issue():
    assert submit(*[0, 5, 8]) == 0
