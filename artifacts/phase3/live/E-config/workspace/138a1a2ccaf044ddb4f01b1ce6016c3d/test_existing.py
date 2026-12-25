from service import submit

def test_config_existing():
    assert submit(*[None, 4, 8]) == 4
