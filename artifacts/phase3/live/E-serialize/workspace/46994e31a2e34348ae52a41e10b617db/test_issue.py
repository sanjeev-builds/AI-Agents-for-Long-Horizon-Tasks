from service import submit

def test_serialize_issue():
    assert submit(*[{'x': 0, 'y': None}]) == {'x': 0}
