from service import submit

def test_inventory_existing():
    assert submit(*[2, 3]) == False
