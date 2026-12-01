import pathlib,json,hashlib,csv,re,datetime,sys
m=pathlib.Path(sys.argv[1]); verification=json.loads((m/'modal/verification.json').read_text())
frozen=json.loads((m/'FROZEN.json').read_text())
assert all(hashlib.sha256((m/name).read_bytes()).hexdigest()==digest for name,digest in frozen['sha256'].items())
actual={p.name:p for p in (m/'formal/ds003523').glob('*.json')}
assert set(actual)==set(verification['result_sha256'])
assert all(hashlib.sha256(p.read_bytes()).hexdigest()==verification['result_sha256'][name] for name,p in actual.items())
subjects=json.loads((m/'SUBJECT_LISTS.json').read_text())['ds003523']['confirm']
expected={f'{s}_{ses}.json' for s in subjects for ses in ['ses-01','ses-02','ses-03']}
assert set(actual)<=expected
manifest=m/'admission/ds003523-1.1.0-confirm.sha256'; raw=manifest.read_bytes(); assert b'\r' not in raw
lines=raw.decode().splitlines(); assert len(lines)==1320 and all(re.fullmatch('[a-f0-9]{64}  ds003523/[^\r\n]+',line) for line in lines)
with (m/'admission/ds003523-1.1.0-confirm-files.tsv').open() as f: expected_paths={'ds003523/'+r['path'] for r in csv.DictReader(f,delimiter='\t')}
assert {line.split('  ',1)[1] for line in lines}==expected_paths
assert hashlib.sha256(raw).hexdigest()==verification['manifest_sha256']
state=json.loads((m/'modal/state.json').read_text())
calls=json.loads((m/'modal/modal_calls.json').read_text())
assert len({r['call_id'] for r in calls})==len(calls)==len(state['calls'])
assert {r['call_id'] for r in calls}=={r['call_id'] for r in state['calls']}
with (m/'modal/attempts.tsv').open() as f: attempts=list(csv.DictReader(f,delimiter='\t'))
assert len(attempts)==sum(r['kind']=='analyze' for r in state['calls'])
assert {r['call_id'] for r in attempts}=={r['call_id'] for r in state['calls'] if r['kind']=='analyze'}
assert all(r['attempt']<=3 for r in state['calls'] if r['kind']=='analyze')
assert all(r['checked_epoch']-r['submitted_epoch']>=600 for r in state['calls'] if r.get('checked_epoch'))
out={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'frozen_ok':len(frozen['sha256']),'result_count':len(actual),'all_result_sha256_ok':True,'manifest_count':len(lines),'manifest_sha256':verification['manifest_sha256'],'manifest_paths_unique_and_exact':True,'query_wait_min_seconds':min(r['checked_epoch']-r['submitted_epoch'] for r in state['calls'] if r.get('checked_epoch')),'missing':sorted(expected-set(actual)),'max_analysis_attempts':max(r['attempt'] for r in state['calls'] if r['kind']=='analyze'),'raw_data_downloaded_locally':False}
(m/'modal/final-check.json').write_text(json.dumps(out,indent=2))
progress=m/'modal/PROGRESS.md'; text=progress.read_text(); text=re.sub(r'最后更新时间（UTC）：[^\n]+','最后更新时间（UTC）：'+out['utc'],text)
text+='\n最终验收：modal/final-check.json；全部已交付文件的sha256：modal/ARTIFACTS.sha256。\n'; progress.write_text(text)
paths=[p for p in (m/'modal').rglob('*') if p.is_file() and p.name!='ARTIFACTS.sha256']+list(actual.values())+[manifest]
(m/'modal/ARTIFACTS.sha256').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(m).as_posix()+'\n' for p in sorted(paths)))
print(json.dumps(out,indent=2))
