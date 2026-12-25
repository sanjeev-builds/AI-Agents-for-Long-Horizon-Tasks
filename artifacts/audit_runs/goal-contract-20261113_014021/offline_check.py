import ast,csv,hashlib,json,re
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
import httpx
from demo_run import run_live_demo
root=Path('workspace/current-goal-contract.txt').read_text().strip();root=Path(root)
# Parse source without writing bytecode.
for p in list(Path('src').rglob('*.py'))+list(Path('tests').glob('*.py'))+[Path('demo_run.py')]:
    ast.parse(p.read_text(encoding='utf-8'))
# Refuse every HTTP request while exercising actual offline orchestration and tools.
with patch.object(httpx.Client,'request',side_effect=AssertionError('Offline attempted HTTP')):
    run_live_demo(root/'offline-with-http-prohibited',offline=True)
(root/'offline-http-check.json').write_text(json.dumps({'result':'passed','http_requests_allowed':False,'syntax_check':'passed'},indent=2))
print('Offline HTTP prohibition and syntax checks passed.')
