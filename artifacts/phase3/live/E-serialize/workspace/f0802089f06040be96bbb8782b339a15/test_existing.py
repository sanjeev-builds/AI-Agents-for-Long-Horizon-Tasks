from service import submit

def test_serialize_existing():
    assert submit(*[{'x': 5}]) == {'x': 5}
