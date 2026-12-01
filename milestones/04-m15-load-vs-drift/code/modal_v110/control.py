"""Detached Modal spawn/poll controller. Blinded: session bytes pass only to safe_meta."""
import argparse,datetime,decimal,hashlib,json,os,pathlib,subprocess,sys,time,traceback,shlex,csv,collections
import modal
from policy import stop_reason,FINAL_STATUSES
APP='m15-v110-<run-id>';VOL='m15-ds003523-v110'
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def atomic(p,value):
 tmp=p.with_suffix(p.suffix+'.tmp')
 with tmp.open('w',encoding='utf-8',newline='\n') as f:f.write(value);f.flush();os.fsync(f.fileno())
 tmp.replace(p)
parser=argparse.ArgumentParser();parser.add_argument('command',choices=['run','once','status','finalize']);parser.add_argument('--work',required=True);parser.add_argument('--project',required=True);parser.add_argument('--wsl-work',required=True);args=parser.parse_args()
w=pathlib.Path(args.work);sp=w/'state.json';subjects=json.loads((w/'frozen/SUBJECT_LISTS.json').read_text())['ds003523']['confirm'];sessions=['ses-01','ses-02','ses-03']
state=json.loads(sp.read_text()) if sp.exists() else {'status':'RUNNING','calls':[],'started':utc(),'app':APP,'volume':VOL,'volume_deleted':False,'app_stopped':False,'issues':[]}
def bridge(action):
 cmd=shlex.join(['python3',args.wsl_work+'/bridge.py',args.project,args.wsl_work,action])
 return subprocess.check_output(['wsl','-e','bash','-lc',cmd],text=True).strip()
def results():return {(r['sub'],r['ses']):r['outcome'] for r in state['calls'] if r['kind']=='analyze' and r.get('outcome',{}).get('result_written')}
def save():
 state['updated']=utc();atomic(sp,json.dumps(state,indent=2,ensure_ascii=False))
 atomic(w/'modal_calls.json',json.dumps([{k:v for k,v in r.items() if k!='outcome'} for r in state['calls']],indent=2))
 lines=['utc\tsub\tses\tattempt\tcall_id\tresult_written\texit_code']
 lines+=['\t'.join([r['utc'],r['sub'],r['ses'],str(r['attempt']),r['call_id'],str(r.get('outcome',{}).get('result_written','pending')).lower(),str(r.get('outcome',{}).get('returncode','unknown'))]) for r in state['calls'] if r['kind']=='analyze']
 atomic(w/'attempts.tsv','\n'.join(lines)+'\n')
 ready={r['sub'] for r in state['calls'] if r['kind']=='download' and r.get('outcome',{}).get('status')=='ready'};dataerr={r['sub'] for r in state['calls'] if r['kind']=='download' and r.get('outcome',{}).get('status')=='data_error'};out=results();counts={s:sum(x['metadata']['status']==s for x in out.values()) for s in sorted(FINAL_STATUSES)}
 text='状态：'+state['status']+'\n最后更新时间（UTC）：'+state['updated']+'\n已完成的步骤：冻结26/26核对；首轮221文件哈希基线；启动层24项合成验证；部署；下载就绪 '+str(len(ready))+'/55；会话文件 '+str(len(out))+'/165；status '+json.dumps(counts)+'。\n'
 text+='被试进度（工程状态）：\n|被试|数据|ses-01|ses-02|ses-03|\n|---|---|---|---|---|\n'
 for sub in subjects:text+='|'+sub+'|'+('ready' if sub in ready else 'data_error' if sub in dataerr else '未完成')+'|'+'|'.join(out.get((sub,s),{}).get('metadata',{}).get('status','未完成') for s in sessions)+'|\n'
 text+='未完成对象：'+', '.join(sub+'/'+ses for sub in subjects for ses in sessions if (sub,ses) not in out)+'\n'
 text+='外部资源：应用 '+APP+'；应用已停 '+str(state['app_stopped'])+'；Volume '+VOL+'；Volume已删 '+str(state['volume_deleted'])+'；本月Modal花费 $'+str(state.get('month_cost','未查'))+'（已报告快照，可能延迟）；本次应用费用 $'+str(state.get('app_cost','未查'))+'。\n'
 text+='Modal调用编号：见modal_calls.json（逐个spawn后立即写盘）；尝试/退出码：attempts.tsv；原始stderr：stderr/（每次尝试独立文件）。\n'
 text+='产物路径与sha256：verification.json（取回后）与ARTIFACTS.sha256（收尾）；冻结清单sha256 '+json.loads((w/'baseline.json').read_text())['manifest_sha256']+'；启动层哈希 '+json.dumps({n:hashlib.sha256((w/n).read_bytes()).hexdigest() for n in ['app.py','control.py','bridge.py','check_frozen.py','safe_meta.py','policy.py','requirements-runner.txt']})+'\n'
 text+='下一步从哪接：'+state.get('next','控制器按≥600秒间隔查询，不重复提交已有调用。')+'\n工作目录：'+args.work+'\n'
 if state.get('stop_reason'):text+='卡点：'+state['stop_reason']+'\n'
 atomic(w/'PROGRESS.md',text);bridge('sync')
def billing():
 p=subprocess.run([sys.executable,'-m','modal','billing','report','--for','this month','--json'],capture_output=True,text=True)
 if p.returncode:
  state['month_cost']='未查';state['issues'].append({'utc':utc(),'billing_error':p.stderr});save();raise RuntimeError('Billing lookup failed; repair CLI before submission')
 raw=json.loads(p.stdout);atomic(w/'billing-latest.json',json.dumps(raw,indent=2))
 if not (w/'billing-before.json').exists():atomic(w/'billing-before.json',json.dumps(raw,indent=2))
 state['last_billing_epoch']=time.time();state['month_cost']=str(sum((decimal.Decimal(r['cost']) for r in raw),decimal.Decimal(0)));app_rows=[r for r in raw if r.get('description')==APP];state['app_cost']=str(sum((decimal.Decimal(r['cost']) for r in app_rows),decimal.Decimal(0))) if app_rows else '未查到（账单尚未列出本次应用）'
 if decimal.Decimal(state['month_cost'])>=20:stop('Monthly reported Modal spend reached USD20')
def stop(reason):
 state['status']='BLOCKED';state['stop_reason']=reason;state['next']='硬停止条件：Docker Claude读原文与状态；保留Volume，不继续提交。';save()
 for r in state['calls']:
  if not r.get('finished'):
   try:modal.FunctionCall.from_id(r['call_id']).cancel(terminate_containers=True);r['cancelled_utc']=utc()
   except Exception as e:state['issues'].append({'cancel_error':str(e),'call_id':r['call_id']})
 save();raise SystemExit(2)
def spawn(kind,sub,ses=None):
 attempt=1+sum(r['kind']==kind and r['sub']==sub and r.get('ses')==ses for r in state['calls'])
 fc=modal.Function.from_name(APP,kind).spawn(*([sub,ses,attempt] if ses else [sub]))
 row={'utc':utc(),'submitted_epoch':time.time(),'kind':kind,'sub':sub,'ses':ses,'attempt':attempt,'call_id':fc.object_id,'finished':False}
 state['calls'].append(row);save();print('spawn',kind,sub,ses,attempt,fc.object_id,flush=True)
def poll():
 now=time.time()
 if now-state.get('last_poll_round_epoch',0)<600:return
 # Wait for the full newly submitted batch to age 600s before a round.
 fresh=[r for r in state['calls'] if not r.get('finished') and 'checked_epoch' not in r]
 if fresh and now-max(r['submitted_epoch'] for r in fresh)<600:return
 eligible=[r for r in state['calls'] if not r.get('finished') and now-r.get('checked_epoch',r['submitted_epoch'])>=600]
 if not eligible:return
 state['last_poll_round_epoch']=now;save()
 for r in eligible:
  r['checked_epoch']=time.time();save()
  try:out=modal.FunctionCall.from_id(r['call_id']).get(timeout=0)
  except (modal.exception.TimeoutError,TimeoutError):continue
  except (modal.exception.ConnectionError,modal.exception.ServiceError,modal.exception.InternalError) as e:
   state['issues'].append({'utc':utc(),'query_transport_error':str(e),'call_id':r['call_id']});save();continue
  except Exception:
   err=traceback.format_exc();out={'kind':'frozen_mismatch' if 'FrozenMismatch' in err else 'system_error','result_written':False,'returncode':None,'error':err}
  r['outcome']=out;r['finished']=True
  if r['kind']=='analyze':
   folder=w/'stderr';folder.mkdir(exist_ok=True);atomic(folder/f'{r["sub"]}_{r["ses"]}.attempt-{r["attempt"]}.stderr',out.get('error',''))
   audit=w/'audit';audit.mkdir(exist_ok=True);atomic(audit/f'{r["sub"]}_{r["ses"]}.attempt-{r["attempt"]}.json',json.dumps(out,indent=2))
  save();print('finished',r['kind'],r['sub'],r.get('ses'),out.get('status',out.get('kind')),flush=True)
  reason=stop_reason(r)
  if reason:stop(reason)
def schedule():
 for sub in subjects:
  dl=[r for r in state['calls'] if r['kind']=='download' and r['sub']==sub]
  if not dl:spawn('download',sub);continue
  last=dl[-1]
  if not last['finished']:continue
  if last['outcome'].get('status')=='data_error':continue
  if last['outcome'].get('status')!='ready':spawn('download',sub);continue
  for ses in sessions:
   calls=[r for r in state['calls'] if r['kind']=='analyze' and r['sub']==sub and r['ses']==ses]
   if not calls or (calls[-1]['finished'] and not calls[-1]['outcome'].get('result_written')):spawn('analyze',sub,ses)
def complete():
 for sub in subjects:
  dl=[r for r in state['calls'] if r['kind']=='download' and r['sub']==sub]
  if not dl or not dl[-1]['finished']:return False
  if dl[-1]['outcome'].get('status')=='data_error':continue
  if any((sub,ses) not in results() for ses in sessions):return False
 return True
def retrieve():
 vol=modal.Volume.from_name(VOL);dest=w/'retrieved';dest.mkdir(exist_ok=True)
 for (sub,ses),out in results().items():
  name=f'{sub}_{ses}.json';raw=b''.join(vol.read_file('out/ds003523/'+name));assert hashlib.sha256(raw).hexdigest()==out['sha256'];(dest/name).write_bytes(raw)
 manifests=[];(w/'manifests').mkdir(exist_ok=True)
 for sub in subjects:
  for suffix in ['sha256','json']:
   raw=b''.join(vol.read_file('manifests/'+sub+'.'+suffix));(w/'manifests'/(sub+'.'+suffix)).write_bytes(raw)
   if suffix=='sha256':manifests.extend(raw.decode().splitlines())
 atomic(w/'ds003523-1.1.0-confirm-v110.sha256','\n'.join(sorted(manifests,key=lambda s:s.split('  ',1)[1]))+'\n');save();print('deliver',bridge('deliver'),flush=True)
 verify=json.loads((w/'verification.json').read_text());expected={'ds003523/'+r['path'] for r in csv.DictReader((w/'frozen/admission/ds003523-1.1.0-confirm-files.tsv').open(),delimiter='\t')}
 assert len(manifests)==len(set(manifests))
 if verify['result_files']!=165 or verify['manifest_lines']!=1320 or {x.split('  ',1)[1] for x in manifests}!=expected:
  state['status']='BLOCKED';state['stop_reason']='数据错误或缺失文件；已取回可用结果，资源保留。';save();return
 # Second remote byte check immediately before cleanup; no score decoding.
 for name,h in verify['result_sha256'].items():assert hashlib.sha256(b''.join(vol.read_file('out/ds003523/'+name))).hexdigest()==h
 print('protected',bridge('verify'),flush=True);billing();atomic(w/'billing-after.json',(w/'billing-latest.json').read_text())
 p=subprocess.run([sys.executable,'-m','modal','app','stop',APP,'-y'],capture_output=True,text=True);assert p.returncode==0,p.stderr;state['app_stopped']=True;save()
 p=subprocess.run([sys.executable,'-m','modal','volume','delete',VOL,'-y'],capture_output=True,text=True);assert p.returncode==0,p.stderr;state['volume_deleted']=True
 inventory={}
 for kind in ['app','volume']:
  p=subprocess.run([sys.executable,'-m','modal',kind,'list','--json'],capture_output=True,text=True);assert p.returncode==0,p.stderr;inventory[kind]=json.loads(p.stdout)
 atomic(w/'cloud-inventory-after.json',json.dumps(inventory,indent=2));atomic(w/'cleanup.json',json.dumps({'utc':utc(),'app_stopped':True,'app_history_deleted':False,'volume_deleted':True,'note':'Modal app stop terminates deployment; historical application record is retained by platform.'},indent=2))
 state['status']='DONE';state['next']='Docker Claude读取正式结果；本执行方未解码分数、未运行aggregate或compare_rounds。';billing();save()
def main():
 if args.command=='status':print(json.dumps({'status':state['status'],'calls':len(state['calls']),'results':len(results()),'month_cost':state.get('month_cost'),'next_poll_utc':datetime.datetime.fromtimestamp(max([state.get('last_poll_round_epoch',0)]+[r.get('checked_epoch',r['submitted_epoch']) for r in state['calls'] if not r.get('finished')])+600,datetime.timezone.utc).isoformat()}));return
 if state['status']=='DONE':print('already done');return
 if state['status']=='BLOCKED':
  if not state.get('stop_reason','').startswith('仍在等待云端任务'):raise RuntimeError('Read stopped condition before resume')
  state['status']='RUNNING';state.pop('stop_reason',None)
 billing();save()
 if args.command=='finalize':retrieve();return
 started=time.time();schedule()
 while True:
  poll();schedule()
  if complete():retrieve();break
  if args.command=='once':break
  if time.time()-started>3300:
   state['status']='BLOCKED';state['stop_reason']='仍在等待云端任务；交接退出，云端调用继续且Volume保留。';state['next']='读取state和PROGRESS后以相同参数运行control.py run；不重交已提交调用。';save();break
  time.sleep(30)
  if time.time()-state.get('last_billing_epoch',0)>=600:billing();save()
if __name__=='__main__':
 try:main()
 except SystemExit:raise
 except Exception:
  state['launcher_exception']=traceback.format_exc();save();raise
