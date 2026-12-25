"""Version 1. Deterministic micro-repositories, public regression and private oracle data."""
from pathlib import Path
from aaflht.maintenance import Oracle

VERSION = "1.0"
# Name, difficulty, issue, broken source, public reproducer, regression, held-out cases.
CASES = [
    ("discount", "simple", "A percentage discount must decrease the order price. Fix the calculation.",
     "def discount(price, percent):\n    return price + price * percent // 100",
     ([200, 10], 180), ([50, 0], 50), [([100, 100], 0), ([130, 20], 104)]),
    ("inventory", "simple", "Stock reservations must be positive and may use the entire available quantity.",
     "def inventory(stock, count):\n    return 0 <= count < stock",
     ([5, 5], True), ([2, 3], False), [([9, 0], False), ([5, -2], False), ([2, 1], True)]),
    ("pages", "simple", "Return the number of pages for a record count. A partial final page still counts. No records means zero pages.",
     "def pages(count, size):\n    return count // size",
     ([11, 10], 2), ([20, 10], 2), [([0, 3], 0), ([1, 4], 1), ([97, 8], 13)]),
    ("expiry", "intermediate", "A session is valid before its expiry time only. Missing expiry must fail closed.",
     "def expiry(now, expires):\n    return expires is None or now <= expires",
     ([40, 40], False), ([39, 40], True), [([0, None], False), ([41, 40], False)]),
    ("config", "intermediate", "Explicit configuration overrides environment then default. Only None means absent. Preserve zero and false.",
     "def config(explicit, env, default):\n    return explicit or env or default",
     ([0, 5, 8], 0), ([None, 4, 8], 4), [([False, True, True], False), ([None, '', 'x'], ''), ([None,None,5],5)]),
    ("serialize", "intermediate", "Drop only null values when serializing a record. Preserve empty strings and false values.",
     "def serialize(record):\n    return {k:v for k,v in record.items() if v}",
     ([{'x':0,'y':None}], {'x':0}), ([{'x':5}], {'x':5}), [([{'a':False,'b':''}], {'a':False,'b':''})]),
    ("date", "intermediate", "Convert DD/MM/YYYY to YYYY-MM-DD and pad day and month to two digits.",
     "def date(value):\n    day, month, year = value.split('/')\n    return f'{year}-{day}-{month}'",
     (['21/12/2026'], '2026-12-21'), (['01/01/2000'], '2000-01-01'), [(['9/2/2025'],'2025-02-09')]),
    ("shipping", "complex", "Shipping is free when the discounted subtotal is at least 100. Otherwise charge 8. Clamp negative subtotal to zero.",
     "def shipping(price, coupon):\n    subtotal = price - coupon\n    return subtotal + (0 if price > 100 else 8)",
     ([110,20],98), ([50,0],58), [([100,0],100), ([5,12],8), ([125,25],100)]),
    ("dedupe", "complex", "Deduplicate labels case-insensitively, trimming whitespace. Keep first spelling and order, omit empty labels.",
     "def dedupe(labels):\n    return sorted(set(labels))",
     ([['b','B','a']],['b','a']), ([['x']],['x']), [([[' X ','x','','Y',' y']],['X','Y'])]),
    ("invoice", "long-horizon", "Compute invoice total. Charge price times quantity, skip nonpositive quantities, cap each percentage discount at 100 and floor it at zero. Round down the discount amount per line. Never charge shipping on an empty invoice.",
     "from billing import line_cost\nfrom dispatch import fee\ndef invoice(rows):\n    return sum(line_cost(*r) for r in rows) + fee(rows)",
     ([[[50,3,20]]], 125), ([[[12,1,0]]],17), [([[]],0), ([[[13,2,200],[30,-2,2]]],5), ([[[19,2,10],[10,1,-5]]],50)])
]


def fixture(folder, case):
    name, difficulty, issue, body, failing, regression, private = case
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=False)
    def write(path, text):
        (root/path).write_bytes((text+"\n").encode())
    write("rules.py", body)
    write("service.py", f"from rules import {name}\n\ndef submit(*args):\n    return {name}(*args)")
    if name == "invoice":
        write("billing.py", "from pricing import reduction\ndef line_cost(price, count, percent):\n    return price - reduction(price, percent)")
        write("pricing.py", "def reduction(amount, percent):\n    return amount * percent // 100")
        write("dispatch.py", "def fee(rows):\n    return 5")
    write("notes.py", "def normalize_note(s):\n    return s.strip()")
    for label, (args, expected) in [("issue", failing), ("existing", regression)]:
        write(f"test_{label}.py", f"from service import submit\n\ndef test_{name}_{label}():\n    assert submit(*{args!r}) == {expected!r}")
    return issue, Oracle(module="service", function="submit", cases=private)
