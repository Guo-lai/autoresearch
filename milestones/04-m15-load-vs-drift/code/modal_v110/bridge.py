"""WSL-only project writes. Arguments: project, WSL staging root, sync|deliver|verify."""
import pathlib,sys,shutil,json,hashlib,datetime
m=pathlib.Path(sys.argv[1]);w=pathlib.Path(sys.argv[2]);action=sys.argv[3];dest=m/'modal_v110';dest.mkdir(exist_ok=True)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def protected():
 base=json.loads((w/'baseline.json').read_text())
 bad=[p for p,h in base['protected_files'].items() if not (m/p).is_file() or digest(m/p)!=h]
 now={str(p.relative_to(m)) for folder in ['modal','formal'] for p in (m/folder).rglob('*') if p.is_file()}
 assert not bad and now==set(base['protected_files']),{'changed':bad,'file_set_changed':now!=set(base['protected_files'])}
 f=json.loads((m/'FROZEN_v1.10.json').read_text())
 assert digest(m/'FROZEN_v1.10.json')==base['manifest_sha256']
 assert all(digest(m/p)==h for p,h in f['sha256'].items())
 return {'frozen_checked':len(f['sha256']),'protected_files':len(now),'protected_unchanged':True}
if action=='sync':
 names=['modal_calls.json','attempts.tsv','state.json','PROGRESS.md','billing-before.json','billing-latest.json','billing-after.json','deployment.json','control.py','app.py','bridge.py','safe_meta.py','check_frozen.py','policy.py','requirements-runner.txt','verification.json','PLAN.md','validation.json','validation.log','cleanup.json','cloud-inventory-before.json','cloud-inventory-after.json','deployment.log','launcher_changes.md','README.md','controller-process.json','validation-control.log']
 for n in names:
  if (w/n).exists():shutil.copyfile(w/n,dest/n)
 for folder in ['stderr','audit','manifests']:
  if (w/folder).exists():shutil.copytree(w/folder,dest/folder,dirs_exist_ok=True)
elif action=='deliver':
 st=json.loads((w/'state.json').read_text()); checked={};metadata={}
 for row in st['calls']:
  if row['kind']!='analyze' or not row.get('outcome',{}).get('result_written'):continue
  src=w/'retrieved'/f'{row["sub"]}_{row["ses"]}.json';out=m/'formal_v110/ds003523'/src.name
  out.parent.mkdir(parents=True,exist_ok=True);h=digest(src);assert h==row['outcome']['sha256']
  if out.exists():assert digest(out)==h
  else:shutil.copyfile(src,out)
  assert digest(out)==h;checked[src.name]=h;metadata[src.name]=row['outcome']['metadata']
 manifest=w/'ds003523-1.1.0-confirm-v110.sha256'
 if manifest.exists():shutil.copyfile(manifest,dest/manifest.name);assert digest(manifest)==digest(dest/manifest.name)
 first=(m/'admission/ds003523-1.1.0-confirm.sha256').read_text().splitlines()
 current=manifest.read_text().splitlines() if manifest.exists() else []
 check={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'result_files':len(checked),'result_sha256':checked,'metadata':metadata,'manifest_lines':len(current),'manifest_sha256':digest(manifest) if manifest.exists() else None,'first_round_line_equal':first==current,'first_round_sorted_line_equal':sorted(first)==sorted(current),'first_round_sha256':digest(m/'admission/ds003523-1.1.0-confirm.sha256'),**protected()}
 (w/'verification.json').write_text(json.dumps(check,indent=2));shutil.copyfile(w/'verification.json',dest/'verification.json')
 print(json.dumps({k:v for k,v in check.items() if k not in ['metadata','result_sha256']}))
elif action=='verify':print(json.dumps(protected()))
else:raise ValueError(action)
