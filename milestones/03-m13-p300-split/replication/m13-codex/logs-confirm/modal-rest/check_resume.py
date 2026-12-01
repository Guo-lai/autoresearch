import ast, hashlib, json
from pathlib import Path
import modal
from modal_control import FIXED, DEV, statuses

w=Path(__file__).parent
for name in ('resume_control.py','modal_rep.py'): ast.parse((w/name).read_text())
assert hasattr(modal.App,'app_id')
assert hasattr(modal.exception,'TimeoutError')
s=json.loads((w/'progress.json').read_bytes())
done={(x['dataset'],x['subject']) for x in statuses('<PROJECT_ROOT>/replications/m13-codex') if x['status'] in ('ok','excluded')}
assert len(done)==23
assert len([x for x in s['active_batch'] if tuple(x) not in done])==7
assert len([x for x in FIXED if x not in done])==22
for n,expected in json.loads((w/'frozen-hashes.json').read_bytes()).items():
 assert hashlib.sha256((w/'payload'/n).read_bytes()).hexdigest()==expected
assert all(x['status']=='ok' for x in s['dev'])
assert len(DEV)==2
print('PASS: syntax, SDK call APIs, 23 preserved successes, 7 interrupted, 22 pending, 2 reusable developers, frozen payload hashes unchanged')
