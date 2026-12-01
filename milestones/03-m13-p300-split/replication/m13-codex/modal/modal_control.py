"""Small-file control plane. All dataset access and analysis run in Modal."""
import argparse, base64, concurrent.futures, csv, datetime, hashlib, io, json, os
from pathlib import Path
import subprocess, sys
from decimal import Decimal

FIXED = [(d,s) for d,ss in [('BI2013a',range(2,25)),('Huebner2017',range(2,14)),('Lee2019_ERP',[2,5,10,13,20,25,29,33,41,54])] for s in ss]
DEV = [('Huebner2017',1),('Lee2019_ERP',1)]
FIELDS = ['dataset','subject','attempt','rc','elapsed_s','peak_rss_kib','stage','status']
RATE = Decimal('0.0000131') + Decimal(12)*Decimal('0.00000222')

def ws(code, data=None):
    b = base64.b64encode(code.encode()).decode()
    cmd = 'python3 -c '+"\"import base64;exec(base64.b64decode('"+b+"'))\""
    p = subprocess.run(['wsl','-e','bash','-lc',cmd],input=data,capture_output=True)
    if p.returncode: raise RuntimeError('WSL small-file operation failed: '+p.stderr.decode(errors='replace')[:1000])
    return p.stdout

def write_file(path, data, protect=False):
    code = '''import os,sys,json,uuid
from pathlib import Path
p=Path(PATH)
p.parent.mkdir(parents=True,exist_ok=True)
if PROTECT and p.exists() and json.loads(p.read_bytes()).get('status') in ('ok','excluded'):
 print('preserved');sys.exit(0)
t=p.with_name(p.name+'.'+uuid.uuid4().hex+'.part')
t.write_bytes(sys.stdin.buffer.read());os.replace(t,p);print('written')
'''.replace('PATH',repr(str(path))).replace('PROTECT',repr(protect))
    return ws(code,data).decode().strip()

def statuses(rep):
    code = 'from pathlib import Path;import json;R=Path('+repr(rep)+');J='+repr(FIXED)+';print(json.dumps([{ "dataset":d,"subject":s,"status":json.loads((R/"INDEPENDENT"/d/(str(s)+".json")).read_bytes()).get("status") if (R/"INDEPENDENT"/d/(str(s)+".json")).exists() else "missing"} for d,s in J]))'
    return json.loads(ws(code))

def total_cost(raw):
    rows=json.loads(raw)
    if not isinstance(rows,list): raise ValueError('unknown billing schema; gate closed')
    costs=[Decimal(x['cost']) for x in rows]
    if any(not x.is_finite() or x<0 for x in costs): raise ValueError('invalid bill')
    return sum(costs,Decimal(0))

def parallel(function,jobs):
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(10,len(jobs))) as pool:
        futures={pool.submit(function.remote,d,s):(d,s) for d,s in jobs}
        out=[]
        for f in concurrent.futures.as_completed(futures):
            d,s=futures[f]
            try:out.append(f.result())
            except Exception as e:out.append({'dataset':d,'subject':s,'rc':70,'error_type':type(e).__name__,'error':str(e)[:1500]})
        return out

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--work-root',required=True);ap.add_argument('--rep-root',required=True)
    args=ap.parse_args();W=Path(args.work_root).resolve();rep=args.rep_root.rstrip('/')
    if (W/'progress.json').exists():
        previous=json.loads((W/'progress.json').read_bytes())
        if previous.get('resume') or previous.get('recovery') or any(x.get('status') in ('ok','excluded') for x in previous.get('dev',[])):
            raise RuntimeError('Existing completed work/attempt ledger: use recovery_control.py; this initial entrypoint would repeat developers')
    os.environ['M13_PAYLOAD_DIR']=str(W/'payload')
    import modal_rep as m
    import modal
    log=rep+'/logs-confirm/modal-rest'
    state={'state':'preparing','submitted':0,'retrieved':0,'blockers':[],'downloads':[],'dev':[],'batches':[]}
    rows=[dict(dataset=d,subject=s,attempt=0,rc='',elapsed_s='',peak_rss_kib='',stage='pending',status='not_submitted') for d,s in FIXED]
    devrows=[];submitted=set();returned=set()
    def store(name,data):
        if not isinstance(data,bytes):data=data.encode()
        (W/name.replace('/','__')).write_bytes(data)
        write_file(log+'/'+name,data)
    def snapshot():
        state['updated_utc8']=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()
        store('progress.json',json.dumps(state,indent=2))
        for name,rr in [('status.tsv',rows),('dev/status.tsv',devrows)]:
            buf=io.StringIO();wr=csv.DictWriter(buf,fieldnames=FIELDS,delimiter='\t',lineterminator='\n');wr.writeheader();wr.writerows(rr);store(name,buf.getvalue())
    def bill(label):
        cmd=[sys.executable,'-m','modal','billing','report','--for','this month','--json']
        p=subprocess.run(cmd,capture_output=True)
        store('billing-'+label+'.stdout',p.stdout);store('billing-'+label+'.stderr',p.stderr)
        store('billing-'+label+'.command.txt','modal billing report --for "this month" --json\nrc='+str(p.returncode)+'\n')
        if p.returncode:raise RuntimeError('billing query failed; gate closed')
        cost=total_cost(p.stdout);state['current_month_usd']=str(cost);snapshot();return cost
    def accept(result,dev=False):
        d,s=result['dataset'],result['subject'];key=d+'-'+str(s)
        returned.add((d,s));state['retrieved']=len(returned)
        rr=devrows if dev else rows
        if not dev:rr[:]=[r for r in rr if (r['dataset'],r['subject'])!=(d,s)]
        prefix='dev/' if dev else ''
        if 'attempts' not in result:
            rr.append(dict(dataset=d,subject=s,attempt=1,rc=result.get('rc',70),elapsed_s='',peak_rss_kib='',stage='analysis',status='remote_error'))
            state['blockers'].append('remote analysis error: '+key)
            store(prefix+key+'.error.json',json.dumps(result,indent=2));snapshot();return
        for suffix in ('stdout','stderr'):store(prefix+key+'.'+suffix,result[suffix])
        for item in result.get('attempt_logs',[]):
            for suffix in ('stdout','stderr'):store(prefix+key+'.attempt-'+str(item['attempt'])+'.'+suffix,item[suffix])
        for row in result['attempts']:rr.append(dict(row,stage='analysis',status=result['status']))
        if result.get('output') is not None:
            dest=log+'/dev/'+key+'.json' if dev else rep+'/INDEPENDENT/'+d+'/'+str(s)+'.json'
            disposition=write_file(dest,result['output'],protect=not dev)
            state.setdefault('transfers',[]).append({'dataset':d,'subject':s,'bytes':len(result['output']),'sha256':hashlib.sha256(result['output']).hexdigest(),'destination':dest,'disposition':disposition})
        if result['attempts'][-1]['rc']!=0 or result['status'] not in ('ok','excluded'):state['blockers'].append('analysis unsuccessful: '+key)
        if dev:state['dev'].append({'dataset':d,'subject':s,'attempts':result['attempts'],'status':result['status'],'remote_wall_s':result.get('remote_wall_s')})
        snapshot()
    try:
        for name in ('modal_rep.py','modal_control.py'):write_file(rep+'/modal/'+name,(W/name).read_bytes())
        for name in ('billing-before.stdout','frozen-hashes.json','initial-status.json'):store(name,(W/name).read_bytes())
        snapshot()
        baseline=bill('start');state['baseline_month_usd']=str(baseline)
        if baseline>=20:raise RuntimeError('monthly bill already reached $20')
        with modal.enable_output(),m.app.run():
            env=m.environment.remote();store('environment.json',json.dumps(env,indent=2))
            text=['2026-11-09 | 执行模型：Windows Codex（GPT-6）','','# Modal 环境实测','','Modal Function；cpu=1；memory=12288 MiB；timeout=10800 秒；并发最多 10。','',
                  '实际镜像：`'+env['image_id']+'`','CPU：`'+env['cpu_model']+'`','架构：`'+env['machine']+'`','Python：`'+env['python'].replace('\n',' ')+'`','','| 包 | 本机要求 | 云端实测 | 对照 |','|---|---|---|---|']
            text+=['| '+p+' | '+v+' | '+env['versions'][p]+' | '+('一致' if v==env['versions'][p] else '差异')+' |' for p,v in m.PINS.items()]
            text+=['','环境变量：'+', '.join(k+'='+v for k,v in m.ENV.items()),'','冻结数据根直接挂载 Volume，冻结登记以原路径放入镜像；两个冻结脚本未修改。','只上传所选小文件，未上传本机数据或凭据。','','来源：`modal-rest/environment.json`；`modal/modal_rep.py`；https://modal.com/docs/guide/resources']
            write_file(rep+'/logs-confirm/MODAL_ENV.md',('\n'.join(text)+'\n').encode())
            state['state']='dev_download';snapshot()
            dl=parallel(m.download,DEV);state['downloads']+=dl;store('dev/downloads.json',json.dumps(dl,indent=2));snapshot()
            for r in dl:devrows.append(dict(dataset=r['dataset'],subject=r['subject'],attempt=1,rc=r['rc'],elapsed_s=r.get('elapsed_s',''),peak_rss_kib=r.get('peak_rss_kib',''),stage='download',status='verified' if r['rc']==0 else 'failed'))
            snapshot()
            if any(x['rc']!=0 for x in dl):raise RuntimeError('development download/hash gate failed; analysis not submitted')
            if bill('dev-download')>=20:raise RuntimeError('monthly bill reached $20 after download')
            state['state']='dev_analysis';snapshot()
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                fs={pool.submit(m.analyze.remote,d,s):(d,s) for d,s in DEV}
                submitted.update(DEV);state['submitted']=len(submitted);snapshot()
                for f in concurrent.futures.as_completed(fs):
                    d,s=fs[f]
                    try:r=f.result()
                    except Exception as e:r={'dataset':d,'subject':s,'rc':70,'error_type':type(e).__name__,'error':str(e)[:1500]}
                    accept(r,True)
            cumulative=bill('after-dev')
            if state['blockers']:raise RuntimeError('development analysis failed; confirmation gate closed')
            units=[]
            for d,s in DEV:
                download=next(x for x in dl if (x['dataset'],x['subject'])==(d,s))
                analysis=next(x for x in state['dev'] if (x['dataset'],x['subject'])==(d,s))
                seconds=download['elapsed_s']+(analysis['remote_wall_s'] or sum(x['elapsed_s'] for x in analysis['attempts']))
                units.append({'dataset':d,'subject':s,'download_s':download['elapsed_s'],'analysis_attempts':analysis['attempts'],'estimated_usd':str(Decimal(str(seconds))*RATE)})
            forecast=max(max(Decimal(x['estimated_usd']) for x in units),max(Decimal(0),cumulative-baseline)/2)*45
            state['cost_projection']={'unit_jobs':units,'rate_usd_s':str(RATE),'method':'max(two dev download+analysis resource estimates) * 45; no free credits deducted; further retries and storage extra','forecast_45_usd':str(forecast),'month_plus_forecast_usd':str(cumulative+forecast),'gate_usd':'18','pass':cumulative+forecast<=18}
            store('dev/cost-projection.json',json.dumps(state['cost_projection'],indent=2));snapshot()
            if cumulative+forecast>18:raise RuntimeError('month + 45-job projection exceeds $18; confirmation not submitted')
            current=statuses(rep);pending=[(x['dataset'],x['subject']) for x in current if x['status'] not in ('ok','excluded')]
            for x in current:
                if x['status'] in ('ok','excluded'):
                    r=next(r for r in rows if (r['dataset'],r['subject'])==(x['dataset'],x['subject']));r.update(stage='skipped',status=x['status'],rc=0)
            for offset in range(0,len(pending),10):
                index=str(offset//10+1)
                if bill('before-batch-'+index)>=20:raise RuntimeError('monthly bill reached $20; stop new submissions')
                batch=pending[offset:offset+10];state['state']='confirmation_download';state['active_batch']=batch;snapshot()
                downloads=parallel(m.download,batch);state['downloads']+=downloads;store('batch-'+index+'-downloads.json',json.dumps(downloads,indent=2));snapshot()
                if any(x['rc']!=0 for x in downloads):raise RuntimeError('confirmation download/hash gate failed; stop before analysis')
                if bill('batch-'+index+'-download')>=20:raise RuntimeError('monthly bill reached $20 after download')
                state['state']='confirmation_analysis';snapshot()
                with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
                    fs={pool.submit(m.analyze.remote,d,s):(d,s) for d,s in batch};submitted.update(batch);state['submitted']=len(submitted);snapshot()
                    for f in concurrent.futures.as_completed(fs):
                        d,s=fs[f]
                        try:r=f.result()
                        except Exception as e:r={'dataset':d,'subject':s,'rc':70,'error_type':type(e).__name__,'error':str(e)[:1500]}
                        accept(r)
                cumulative=bill('after-batch-'+index);state['batches'].append({'jobs':batch,'cumulative_usd':str(cumulative)});snapshot()
                if cumulative>=20:raise RuntimeError('monthly bill reached $20; no further submissions')
            state['state']='completed' if not state['blockers'] else 'completed_with_errors'
    except Exception as e:
        state['state']='blocked';state['blockers'].append(type(e).__name__+': '+str(e)[:1500])
        print('BLOCKED:',type(e).__name__,str(e)[:500],flush=True)
    finally:
        try:state['final_statuses']=statuses(rep)
        except Exception as e:state['blockers'].append('status reconciliation failed: '+type(e).__name__)
        try:bill('after')
        except Exception as e:state['blockers'].append('final bill failed: '+str(e)[:300])
        if submitted==returned:
            p=subprocess.run([sys.executable,'-m','modal','volume','delete',m.VOLUME_NAME,'--yes'],capture_output=True)
            store('volume-delete.stdout',p.stdout);store('volume-delete.stderr',p.stderr)
            store('volume-delete.command.txt','modal volume delete '+m.VOLUME_NAME+' --yes\nrc='+str(p.returncode)+'\n');state['volume_delete_rc']=p.returncode
        else:state['blockers'].append('volume retained: not all submitted jobs retrieved')
        snapshot()
        print(json.dumps({k:state.get(k) for k in ('state','submitted','retrieved','current_month_usd','volume_delete_rc','blockers')},ensure_ascii=False),flush=True)
    return 0 if state['state']=='completed' else 2

if __name__=='__main__':raise SystemExit(main())
