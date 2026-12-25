import ast, csv, hashlib, importlib, json, re, zipfile
from pathlib import Path
from decimal import Decimal
root=Path.cwd(); audit=root/'artifacts/audit-20261114-current'
syntax=[]
for folder in ['src','tests','scripts','audit-round2']:
 for p in (root/folder).rglob('*.py'):
  ast.parse(p.read_text(encoding='utf-8-sig'));syntax.append(str(p.relative_to(root)))
ast.parse((root/'demo_run.py').read_text(encoding='utf-8-sig'))
for p in (root/'src/aaflht').glob('*.py'):importlib.import_module('aaflht.'+p.stem)
changes=[];seen=set()
with zipfile.ZipFile(audit/'checkpoint.zip') as z:
 for name in z.namelist():
  name=name.replace('\\','/')
  if name.endswith('/'):continue
  seen.add(name);p=root/name
  old=hashlib.sha256(z.read(name)).hexdigest();new=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
  if old!=new:changes.append(dict(path=name,before=old,after=new))
for folder in ['src','tests','scripts','examples']:
 for p in (root/folder).rglob('*'):
  name=p.relative_to(root).as_posix()
  if p.is_file() and '__pycache__' not in name and name not in seen:changes.append(dict(path=name,before=None,after=hashlib.sha256(p.read_bytes()).hexdigest()))
(audit/'change-manifest.json').write_text(json.dumps(changes,indent=2))
missing=[]
for p in [root/'README.md',root/'PRESENTATION_GUIDE.md',root/'RELEASE_READINESS.md',root/'scripts/README.md']:
 for target in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding='utf-8')):
  if '://' in target or target.startswith('#'):continue
  if not (p.parent/target.split('#')[0]).exists():missing.append([p.name,target])
monthly={};rows=0
with (root/'examples/sales.csv').open() as f:
 for row in csv.DictReader(f):
  rows+=1;m=row['date'][:7];monthly[m]=monthly.get(m,Decimal(0))+Decimal(row['revenue'])
report=json.loads((root/'examples/monthly_revenue.json').read_text(),parse_float=Decimal)
assert report['monthly_breakdown']==monthly and report['total_revenue']==sum(monthly.values())
result=dict(syntax_files=len(syntax)+1,imports='all core modules passed',missing_current_doc_links=missing,canonical_rows=rows,canonical_months={k:str(v) for k,v in monthly.items()},canonical_total=str(sum(monthly.values())),checkpoint_sha256=hashlib.sha256((audit/'checkpoint.zip').read_bytes()).hexdigest(),changes=len(changes))
(audit/'integrity-checks.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
