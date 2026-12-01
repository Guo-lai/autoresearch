"""Retrieve committed output after an authorized hard stop; no cloud resubmission."""
import argparse,hashlib,json,pathlib,subprocess,datetime
import modal
from concurrent.futures import ThreadPoolExecutor
from safe_meta import metadata
p=argparse.ArgumentParser(); p.add_argument('--work',required=True); p.add_argument('--project',required=True); p.add_argument('--wsl-work',required=True); args=p.parse_args()
w=pathlib.Path(args.work); s=json.loads((w/'state.json').read_text()); assert s['status']=='BLOCKED'
vol=modal.Volume.from_name('m15-ds003523'); target=w/'retrieved'; target.mkdir(exist_ok=True)
subjects=json.loads((w/'frozen/SUBJECT_LISTS.json').read_text())['ds003523']['confirm']
allowed={f'{sub}_{ses}.json':(sub,ses) for sub in subjects for ses in ['ses-01','ses-02','ses-03']}
known=[r['outcome']['metadata'] for r in s['calls'] if r.get('outcome',{}).get('kind')=='result']
assert known
identity={k:known[0][k] for k in ['fingerprint','R_REPS','N_PERM']}
prior={f'{r["sub"]}_{r["ses"]}.json':r['outcome'] for r in s['calls'] if r.get('outcome',{}).get('kind')=='result'}
def fetch_result(entry):
    name=pathlib.PurePosixPath(entry.path).name
    if name not in allowed: return None
    sub,ses=allowed[name]; dest=target/name
    if dest.exists() and name in prior and hashlib.sha256(dest.read_bytes()).hexdigest()==prior[name]['sha256']:
        raw=dest.read_bytes(); audit=prior[name]
    else:
        raw=b''.join(vol.read_file('out/ds003523/'+name))
        audit=json.loads(b''.join(vol.read_file('audit/'+name)))
    meta=metadata(raw)
    assert (meta.get('dataset'),meta.get('subject'),meta.get('session'),meta.get('drop_run'))==('ds003523',sub,ses,None)
    assert meta.get('status') in ('done','excluded','failed') and all(meta.get(k)==v for k,v in identity.items())
    assert audit['result_written'] and audit['metadata']==meta and audit['sha256']==hashlib.sha256(raw).hexdigest()
    tmp=dest.with_suffix('.partial'); tmp.write_bytes(raw); tmp.replace(dest)
    return sub,ses,audit
count=0
with ThreadPoolExecutor(max_workers=8) as pool:
  for recovered in pool.map(fetch_result,list(vol.iterdir('out/ds003523'))):
    if recovered is None: continue
    sub,ses,audit=recovered
    row=[r for r in s['calls'] if r['kind']=='analyze' and r['sub']==sub and r['ses']==ses][-1]
    if row.get('outcome',{}).get('kind')!='result':
        row['outcome_before_volume_recovery']=row.get('outcome')
        row['outcome']=audit; row['finished']=True; row['recovered_from_volume_audit']=True
    count+=1
    if count%20==0: print('verified_results',count,flush=True)
manifest=[]
def fetch_manifest(sub):
    raw=b''.join(vol.read_file('manifests/'+sub+'.sha256')); (target/(sub+'.sha256')).write_bytes(raw)
    (target/(sub+'-download.json')).write_bytes(b''.join(vol.read_file('manifests/'+sub+'.json')))
    return [line for line in raw.decode().splitlines() if line]
with ThreadPoolExecutor(max_workers=8) as pool:
    for lines in pool.map(fetch_manifest,subjects): manifest.extend(lines)
assert len(manifest)==1320
import csv
with (w/'frozen/admission/ds003523-1.1.0-confirm-files.tsv').open() as f: expected={'ds003523/'+r['path'] for r in csv.DictReader(f,delimiter='\t')}
assert {r.split('  ',1)[1] for r in manifest}==expected
(w/'merged.sha256').write_bytes(('\n'.join(sorted(manifest,key=lambda r:r.split('  ',1)[1]))+'\n').encode())
s['salvaged_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat(); s['salvaged_results']=count
s['next']='Docker Claude 审阅冻结代码通道集合错误；已有会话结果和1320行数据清单已取回并核验。Volume与部署保留。'
for r in s['calls']:
    if not r['finished']:
        modal.FunctionCall.from_id(r['call_id']).cancel(terminate_containers=True)
        r['cancel_requested_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
        r['finished']=True
        r['outcome']={'kind':'stopped_by_policy','result_written':False,'error':'因另一会话达到冻结代码三次无结果停止条件而取消；本调用未提前查询。'}
(w/'state.json').write_text(json.dumps(s,indent=2))
lines=['utc\tsub\tses\tattempt\tcall_id\tresult_written']
for r in s['calls']:
    if r['kind']=='analyze': lines.append('\t'.join([r['utc'],r['sub'],r['ses'],str(r['attempt']),r['call_id'],str(r.get('outcome',{}).get('result_written',False)).lower()]))
(w/'attempts.tsv').write_text('\n'.join(lines)+'\n')
(w/'modal_calls.json').write_text(json.dumps([{k:v for k,v in r.items() if k not in ['outcome','outcome_before_volume_recovery']} for r in s['calls']],indent=2))
command='python3 '+args.wsl_work+'/bridge.py '+args.project+' '+args.wsl_work+' deliver'
print(subprocess.check_output(['wsl','-e','bash','-lc',command],text=True))
verify=json.loads((w/'verification.json').read_text())
results={(r['sub'],r['ses']):r['outcome']['metadata']['status'] for r in s['calls'] if r.get('outcome',{}).get('kind')=='result'}
progress='状态：BLOCKED\n最后更新时间（UTC）：'+s['salvaged_utc']+'\n已完成：启动前与取回后冻结22/22核对；runner全量依赖导出；55人1320文件内容校验；165会话已首提；'+str(count)+'个有效会话结果原样取回并逐文件核对sha256。\n'
progress+='卡点：'+s['stop_reason']+'\n'
progress+='\n被试完成情况（仅工程状态）：\n|被试|ses-01|ses-02|ses-03|\n|---|---|---|---|\n'
for sub in subjects: progress+='|'+sub+'|'+'|'.join(results.get((sub,ses),'缺失') for ses in ['ses-01','ses-02','ses-03'])+'|\n'
progress+='\n未完成会话：'+', '.join(sub+'/'+ses for sub in subjects for ses in ['ses-01','ses-02','ses-03'] if (sub,ses) not in results)+'\n'
progress+='产物：'+args.project+'/formal/ds003523/*.json；'+args.project+'/admission/ds003523-1.1.0-confirm.sha256；'+args.project+'/modal/。逐文件路径与sha256：modal/verification.json。\n清单sha256：'+verify['manifest_sha256']+'\n'
progress+='外部资源：Modal应用 m1x-<run-id>（ap-<redacted>）保留；Volume m15-ds003523 未删；本月CLI已报告费用 $'+str(s.get('month_cost','未查'))+'（可能延迟）。调用编号全部在modal_calls.json；逐次尝试在attempts.tsv。\n'
progress+='下一步从哪接：'+s['next']+'\n工作目录：'+args.work+'\n'
(w/'PROGRESS.md').write_text(progress)
command='python3 '+args.wsl_work+'/bridge.py '+args.project+' '+args.wsl_work+' sync'
subprocess.check_call(['wsl','-e','bash','-lc',command]); print('salvaged',count,'volume retained')
