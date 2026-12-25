from service import submit

def test_inventory_issue():
    assert submit(*[5, 5]) == True
