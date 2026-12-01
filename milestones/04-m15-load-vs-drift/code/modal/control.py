import argparse,datetime,decimal,hashlib,json,os,pathlib,subprocess,sys,time,traceback
import modal
APP='m1x-<run-id>'; VOL='m15-ds003523'
def utc(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def atomic(path,value):
    tmp=path.with_suffix(path.suffix+'.tmp')
    with tmp.open('w',encoding='utf-8',newline='\n') as f: f.write(value); f.flush(); os.fsync(f.fileno())
    tmp.replace(path)
parser=argparse.ArgumentParser(); parser.add_argument('command',choices=['run','once']); parser.add_argument('--work',required=True); parser.add_argument('--project',required=True); parser.add_argument('--wsl-work',required=True)
args=parser.parse_args(); w=pathlib.Path(args.work); state_path=w/'state.json'
subjects=json.loads((w/'frozen/SUBJECT_LISTS.json').read_text())['ds003523']['confirm']; sessions=['ses-01','ses-02','ses-03']
state=json.loads(state_path.read_text()) if state_path.exists() else {'status':'RUNNING','calls':[],'started':utc(),'app':APP,'volume':VOL,'volume_deleted':False,'app_deleted':False,'issues':[]}
def bridge(action):
    command='python3 '+args.wsl_work+'/bridge.py '+args.project+' '+args.wsl_work+' '+action
    return subprocess.check_output(['wsl','-e','bash','-lc',command],text=True).strip()
def save():
    state['updated']=utc(); atomic(state_path,json.dumps(state,indent=2,ensure_ascii=False))
    atomic(w/'modal_calls.json',json.dumps([{k:v for k,v in r.items() if k not in ['outcome']} for r in state['calls']],indent=2))
    lines=['utc\tsub\tses\tattempt\tcall_id\tresult_written']
    lines += ['\t'.join([r['utc'],r['sub'],r.get('ses',''),str(r['attempt']),r['call_id'],str(r.get('outcome',{}).get('result_written',False)).lower()]) for r in state['calls'] if r['kind']=='analyze']
    atomic(w/'attempts.tsv','\n'.join(lines)+'\n')
    ready={r['sub'] for r in state['calls'] if r['kind']=='download' and r.get('outcome',{}).get('status')=='ready'}
    dataerr={r['sub'] for r in state['calls'] if r['kind']=='download' and r.get('outcome',{}).get('status')=='data_error'}
    results={(r['sub'],r['ses']):r['outcome']['metadata']['status'] for r in state['calls'] if r['kind']=='analyze' and r.get('outcome',{}).get('kind')=='result'}
    counts={k:list(results.values()).count(k) for k in ['done','excluded','failed']}
    text='状态：'+state['status']+'\n最后更新时间（UTC）：'+state['updated']+'\n已完成：冻结22/22核对；runner依赖导出；部署；下载就绪 '+str(len(ready))+'/55；会话结果 '+str(len(results))+'/165；status '+json.dumps(counts)+'。\n'
    text+='下载完成被试：'+', '.join(sorted(ready))+'\n下载未完成被试：'+', '.join(sorted(set(subjects)-ready))+'\n数据错误被试：'+', '.join(sorted(dataerr))+'\n'
    text+='未完成会话：'+', '.join(s+'/'+se for s in subjects for se in sessions if (s,se) not in results)+'\n'
    text+='外部资源：应用 '+APP+'；应用已删 '+str(state['app_deleted'])+'；Volume '+VOL+'；Volume已删 '+str(state['volume_deleted'])+'；本月费用 $'+str(state.get('month_cost','未查'))+'（CLI已报告，可能有计费延迟）。\n'
    text+='调用编号：见 modal_calls.json（每个spawn返回后立刻写盘）。尝试：见 attempts.tsv。\n'
    text+='产物与sha256：见 verification.json（取回后生成）；启动层哈希 '+json.dumps({n:hashlib.sha256((w/n).read_bytes()).hexdigest() for n in ['app.py','control.py','safe_meta.py','requirements-runner.txt']})+'\n'
    text+='工作目录：'+args.work+'\n下一步：'+state.get('next','控制器按每次查询相隔≥600秒恢复；先读state.json和modal_calls.json，不重复提交。')+'\n'
    if state.get('stop_reason'): text+='卡点：'+state['stop_reason']+'\n'
    atomic(w/'PROGRESS.md',text); bridge('sync')
def billing():
    p=subprocess.run([sys.executable,'-m','modal','billing','report','--for','this month','--json'],capture_output=True,text=True)
    if p.returncode:
        state['issues'].append({'utc':utc(),'billing_error':p.stderr}); state['month_cost']='未查'; return
    raw=json.loads(p.stdout); atomic(w/'billing-latest.json',json.dumps(raw,indent=2))
    state['last_billing_epoch']=time.time()
    state['month_cost']=str(sum((decimal.Decimal(r['cost']) for r in raw),decimal.Decimal(0)))
    if decimal.Decimal(state['month_cost'])>=20: stop('本月Modal已报告费用达到20美元')
def stop(reason):
    state['status']='BLOCKED'; state['stop_reason']=reason; state['next']='Docker Claude 读 PROGRESS.md 和工程状态；资源保留，不删Volume。'
    save()
    for r in state['calls']:
        if not r.get('finished'):
            try: modal.FunctionCall.from_id(r['call_id']).cancel(terminate_containers=True)
            except Exception as e: state['issues'].append({'cancel_error':str(e),'call_id':r['call_id']})
    save(); raise SystemExit(2)
def spawn(kind,sub,ses=None):
    # Persist immediately; no batching of call IDs.
    attempt=1+sum(r['kind']==kind and r['sub']==sub and r.get('ses')==ses for r in state['calls'])
    fc=modal.Function.from_name(APP,kind).spawn(*([sub,ses] if ses else [sub]))
    r={'utc':utc(),'submitted_epoch':time.time(),'kind':kind,'sub':sub,'ses':ses,'attempt':attempt,'call_id':fc.object_id,'finished':False}
    state['calls'].append(r); save(); print('spawn',kind,sub,ses,attempt,fc.object_id,flush=True)
def poll():
    # Poll in full rounds as well as enforcing each call's 600-second gate.
    # Reconstruct the last round conservatively across controller restarts.
    if 'last_poll_round_epoch' not in state:
        state['last_poll_round_epoch']=max([r.get('checked_epoch',0) for r in state['calls']]+[0])
    if time.time()-state['last_poll_round_epoch']<600: return
    state['last_poll_round_epoch']=time.time()
    for r in state['calls']:
        if r['finished'] or time.time()-r.get('checked_epoch',r['submitted_epoch'])<600: continue
        r['checked_epoch']=time.time()
        try: out=modal.FunctionCall.from_id(r['call_id']).get(timeout=0)
        except (modal.exception.TimeoutError,TimeoutError): continue
        except Exception as e: out={'kind':'system_error','result_written':False,'error':str(e)}
        r['outcome']=out; r['finished']=True; save()
        print('finished',r['kind'],r['sub'],r.get('ses'),out.get('status',out.get('kind')),flush=True)
        if out.get('kind')=='frozen_mismatch': stop('镜像FROZEN核对不一致：'+str(out))
        if r['kind']=='analyze' and not out.get('result_written') and r['attempt']>=3: stop('冻结formal.py同一会话3次未写结果：'+r['sub']+'/'+r['ses']+'；'+out.get('error',''))
    save()
def schedule():
    for sub in subjects:
        downloads=[r for r in state['calls'] if r['kind']=='download' and r['sub']==sub]
        if not downloads: spawn('download',sub); continue
        latest=downloads[-1]
        if not latest['finished']: continue
        if latest['outcome'].get('status')=='data_error':
            errors=latest['outcome'].get('errors',[])
            transport=errors and all(any(term in e['error'] for term in ['Server Error','Connection','timed out','TLS','timeout']) for e in errors)
            if transport:
                latest['outcome']['original_status']='data_error'
                latest['outcome']['status']='launcher_transport_error'
                state['issues'].append({'utc':utc(),'repair':'transport-only download failures will be retried with frozen hash checks','sub':sub})
                save()
            else: continue
        if latest['outcome'].get('status')!='ready':
            spawn('download',sub); continue
        for ses in sessions:
            calls=[r for r in state['calls'] if r['kind']=='analyze' and r['sub']==sub and r['ses']==ses]
            if not calls or (calls[-1]['finished'] and not calls[-1]['outcome'].get('result_written')): spawn('analyze',sub,ses)
def complete():
    for sub in subjects:
        ds=[r for r in state['calls'] if r['kind']=='download' and r['sub']==sub]
        if not ds or not ds[-1]['finished']: return False
        if ds[-1]['outcome'].get('status')=='data_error': continue
        for ses in sessions:
            rows=[r for r in state['calls'] if r['kind']=='analyze' and r['sub']==sub and r['ses']==ses]
            if not rows or not rows[-1]['finished'] or not rows[-1]['outcome'].get('result_written'): return False
    return True
def retrieve():
    vol=modal.Volume.from_name(VOL); dest=w/'retrieved'; dest.mkdir(exist_ok=True)
    for r in state['calls']:
        if r['kind']!='analyze' or r.get('outcome',{}).get('kind')!='result': continue
        name=f'{r["sub"]}_{r["ses"]}.json'; data=b''.join(vol.read_file('out/ds003523/'+name))
        assert hashlib.sha256(data).hexdigest()==r['outcome']['sha256']; (dest/name).write_bytes(data)
    manifests=[]
    for sub in subjects:
        raw=b''.join(vol.read_file('manifests/'+sub+'.sha256'))
        (dest/(sub+'.sha256')).write_bytes(raw); manifests.extend(raw.decode().splitlines())
        # Download diagnostics are engineering-only.
        (dest/(sub+'-download.json')).write_bytes(b''.join(vol.read_file('manifests/'+sub+'.json')))
    atomic(w/'merged.sha256','\n'.join(sorted(manifests,key=lambda line:line.split('  ',1)[1]))+'\n')
    save(); print('delivery',bridge('deliver'),flush=True); save()
    verify=json.loads((w/'verification.json').read_text())
    if verify['result_files']==165 and verify['manifest_lines']==1320:
        # Verify manifest identities, not just counts, before destructive cleanup.
        import csv
        expected={'ds003523/'+r['path'] for r in csv.DictReader((w/'frozen/admission/ds003523-1.1.0-confirm-files.tsv').open(),delimiter='\t')}
        assert {line.split('  ',1)[1] for line in manifests}==expected and len(manifests)==len(expected)
        p=subprocess.run([sys.executable,'-m','modal','app','stop',APP,'-y'],capture_output=True,text=True); assert p.returncode==0,p.stderr
        state['app_deleted']=True; save()
        p=subprocess.run([sys.executable,'-m','modal','volume','delete',VOL,'-y'],capture_output=True,text=True); assert p.returncode==0,p.stderr
        state['volume_deleted']=True; state['status']='DONE'; state['next']='Docker Claude 原样读取正式结果并自行aggregate；本执行方未接触分数字段。'
    else:
        state['status']='BLOCKED'; state['stop_reason']='数据错误导致交付不齐；结果已取回，Volume保留'; state['next']='Docker Claude 查看数据错误原文。'
    billing(); save()
try:
    if state['status']=='DONE': print('already done'); sys.exit(0)
    if state['status']=='BLOCKED':
        reason=state.get('stop_reason','')
        if reason.startswith('仍在等待云端任务'):
            state['status']='RUNNING'; state.pop('stop_reason',None); state['started']=utc()
        else:
            print('Stopped state requires reading PROGRESS.md and repairing the stated condition before resume.'); sys.exit(2)
    billing(); save(); schedule()
    while True:
        poll(); schedule()
        if complete(): retrieve(); break
        if args.command=='once': break
        if time.time()-datetime.datetime.fromisoformat(state['started']).timestamp()>3300:
            state['status']='BLOCKED'; state['stop_reason']='仍在等待云端任务，控制器按交接规则退出；未取消调用、未删除Volume。'; state['next']='续派control.py run（相同参数），先查看state.json；已提交调用不重交。'; save(); break
        time.sleep(30)
        if time.time()-state.get('last_billing_epoch',0)>=600:
            billing(); state['last_billing_epoch']=time.time(); save()
except SystemExit: raise
except Exception:
    state['status']='BLOCKED'; state['stop_reason']=traceback.format_exc(); save(); raise
