"""Held-out demonstration. No target, filenames, test outcomes or patch supplied to the planner."""
import sys
from pathlib import Path
from aaflht.maintenance import Oracle, build_run
from aaflht.repository import atomic, encode

root = Path(sys.argv[1])
source = root/"returns"
source.mkdir(parents=True,exist_ok=False)
files = {
"checkout.py": """from ledger import balance
from validation import valid
from formatting import currency
def receipt(rows):
    if not valid(rows):
        return 'invalid'
    return currency(balance(rows))""",
"ledger.py": """from sales import sold
from returns import refunded
def balance(rows):
    return sold(rows) + refunded(rows)""",
"sales.py":"""from amount import cents
def sold(rows):
    return sum(cents(x) for x in rows if x[0] == 'sale')""",
"returns.py":"""from amount import cents
def refunded(rows):
    return sum(cents(x) for x in rows if x[0] == 'refund')""",
"amount.py":"""def cents(row):
    return int(row[1]) * int(row[2])""",
"validation.py":"""def valid(rows):
    return all(len(x)==3 and x[0] in ('sale','refund') and x[1]>=0 and x[2]>0 for x in rows)""",
"formatting.py":"""def currency(value):
    return f'{value / 100:.2f}'""",
"test_refunds.py":"""from checkout import receipt
def test_refund_balance():
    assert receipt([['sale',500,2],['refund',150,1]]) == '8.50'""",
"test_sales.py":"""from checkout import receipt
def test_existing():
    assert receipt([['sale',101,3]]) == '3.03'
def test_invalid():
    assert receipt([['bad',1,1]]) == 'invalid'""",
}
for name, body in files.items():
    (source/name).write_bytes((body+"\n").encode())
issue="Refunds wrongly increase the balance on the receipt. Refunds must reduce the sale total. Keep the existing validation and formatting."
oracle=Oracle(module="checkout",function="receipt",cases=[
    ([[["refund",51,3]]],"-1.53"),([[["sale",300,2],["refund",300,2]]],"0.00"),([[]],"0.00")])
atomic(root/"acceptance.json",oracle.model_dump_json())
engine=build_run(root/"transfer",source,issue,oracle)
state=engine.run_task("transfer",issue)
checks=[e.payload["outcome"] for e in engine.logger.read_events() if e.event_type=="repository_check"]
print(encode(dict(status=state.overall_status.value,selected=engine.acceptance.target,
                  tools=state.total_tool_calls,checks=checks)))
