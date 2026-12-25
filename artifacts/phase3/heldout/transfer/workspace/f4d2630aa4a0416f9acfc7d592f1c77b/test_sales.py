from checkout import receipt
def test_existing():
    assert receipt([['sale',101,3]]) == '3.03'
def test_invalid():
    assert receipt([['bad',1,1]]) == 'invalid'
