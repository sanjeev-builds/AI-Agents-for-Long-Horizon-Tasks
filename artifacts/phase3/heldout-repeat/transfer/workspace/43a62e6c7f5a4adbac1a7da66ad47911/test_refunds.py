from checkout import receipt
def test_refund_balance():
    assert receipt([['sale',500,2],['refund',150,1]]) == '8.50'
