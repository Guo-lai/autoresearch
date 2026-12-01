"""Recover existing artifacts; never exceed two analysis attempts per subject."""
import argparse,csv,datetime,hashlib,io,json,os,subprocess,sys,time
from decimal import Decimal
from pathlib import Path
from modal_control import FIXED,statuses,total_cost,write_file,ws

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--work-root',required=True);ap.add_argument('--rep-root',required=True);a=ap.parse_args()
 w=Path(a.work_root);rep=a.rep_root.rstrip('/');log=rep+'/logs-confirm/modal-rest'
 os.environ['M13_PAYLOAD_DIR']=str(w/'payload')
 import modal,modal_rep as m
 s=json.loads((w/'progress.json').read_bytes())
 rec=s.setdefault('recovery',{'calls':[],'old_failures':[],'exhausted':[],'collector_success':False})
 if not rec.get('started'):
  rec['started']=True;rec['prior_blockers']=s['blockers'];s['blockers']=[];s.pop('final_statuses',None)
 fields=['dataset','subject','attempt','rc','elapsed_s','peak_rss_kib','stage','status']
 rows=list(csv.DictReader(io.StringIO((w/'status.tsv').read_text()),delimiter='\t'))
 old=[x for x in s['resume']['calls'] if x['stage']=='analysis']
 accepted={(x['dataset'],x['subject']) for x in s.get('transfers',[]) if '/INDEPENDENT/' in x['destination']}
 def store(name,data):
  if isinstance(data,str):data=data.encode()
  (w/name.replace('/','__')).write_bytes(data);write_file(log+'/'+name,data)
 def save():
  s['updated_utc8']=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()
  store('progress.json',json.dumps(s,indent=2))
  out=io.StringIO();wr=csv.DictWriter(out,fieldnames=fields,delimiter='\t',lineterminator='\n');wr.writeheader();wr.writerows(rows);store('status.tsv',out.getvalue())
 def bill(label):
  p=subprocess.run([sys.executable,'-B','-m','modal','billing','report','--for','this month','--json'],capture_output=True)
  store('billing-'+label+'.stdout',p.stdout);store('billing-'+label+'.stderr',p.stderr)
  store('billing-'+label+'.command.txt','modal billing report --for "this month" --json\nrc='+str(p.returncode)+'\n')
  if p.returncode:raise RuntimeError('billing unavailable; no new submissions')
  cost=total_cost(p.stdout);s['current_month_usd']=str(cost);save();return cost
 def accept(result,record):
  d,subject=result['dataset'],result['subject'];key=d+'-'+str(subject)
  if (d,subject) in accepted:return
  if result.get('available') is False:raise RuntimeError('collector artifact missing: '+key)
  for suffix in ('stdout','stderr'):store(key+'.'+suffix,result[suffix])
  for item in result.get('attempt_logs',[]):
   for suffix in ('stdout','stderr'):store(key+'.attempt-'+str(item['attempt'])+'.'+suffix,item[suffix])
  rows[:]=[r for r in rows if not ((r['dataset'],int(r['subject']))==(d,subject) and r['stage']=='pending')]
  for row in result['attempts']:
   stage='analysis_rc_unavailable' if result.get('rescued') else 'analysis'
   rows.append(dict(row,stage=stage,status=result['status']))
  if result.get('output') is not None:
   dest=rep+'/INDEPENDENT/'+d+'/'+str(subject)+'.json';raw=result['output']
   disposition=write_file(dest,raw,protect=True)
   s['transfers'].append(dict(dataset=d,subject=subject,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),destination=dest,disposition=disposition))
  record['status']=result['status'];record['rescued']=bool(result.get('rescued'))
  if result['status'] in ('ok','excluded'):
   accepted.add((d,subject))
  else:s['blockers'].append('analysis output unsuccessful: '+key)
  s['retrieved']=len({(x['dataset'],x['subject']) for x in s['transfers']})
  print('retrieved '+key+' status='+str(result['status'])+' rescued='+str(bool(result.get('rescued'))),flush=True)
 def spawn(kind,d,subject,start):
  f=m.collect if kind=='collect' else m.analyze
  call=f.spawn(d,subject,start)
  record={'stage':kind,'dataset':d,'subject':subject,'attempt_start':start,'call_id':call.object_id,'received':False}
  rec['calls'].append(record);save();return record
 def poll(record,old_call=False):
  if record['received']:return False
  try:result=modal.FunctionCall.from_id(record['call_id']).get(timeout=0)
  except (TimeoutError,modal.exception.TimeoutError) as e:
   graph=modal.FunctionCall.from_id(record['call_id']).get_call_graph()
   if not graph or all(int(x.status)==0 for x in graph):return False
   record['received']=True;record['terminal_error']='RemoteTimeoutError'
   rec['old_failures'].append({'dataset':record['dataset'],'subject':record['subject'],'attempt_start':record['attempt_start'],'call_id':record['call_id'],'error_type':'RemoteTimeoutError'})
   rows[:]=[r for r in rows if not ((r['dataset'],int(r['subject']))==(record['dataset'],record['subject']) and r['stage']=='pending')]
   rows.append(dict(dataset=record['dataset'],subject=record['subject'],attempt=record['attempt_start'],rc='',elapsed_s='',peak_rss_kib='',stage='function_return_failure',status='transport_failure'))
   save();return True
  except Exception as e:
   # This call is terminal. Re-reading a serialized cloud exception cannot
   # recover an artifact. A new analysis may only use a remaining attempt.
   record['received']=True;record['terminal_error']=type(e).__name__
   rec['old_failures'].append({'dataset':record['dataset'],'subject':record['subject'],'attempt_start':record['attempt_start'],'call_id':record['call_id'],'error_type':type(e).__name__})
   rows[:]=[r for r in rows if not ((r['dataset'],int(r['subject']))==(record['dataset'],record['subject']) and r['stage']=='pending')]
   rows.append(dict(dataset=record['dataset'],subject=record['subject'],attempt=record['attempt_start'],rc='',elapsed_s='',peak_rss_kib='',stage='function_return_failure',status='transport_failure'))
   print('terminal transport failure '+record['dataset']+'-'+str(record['subject']),flush=True)
   save();return True
  accept(result,record);record['received']=True;save();return True
 try:
  for name in ('modal_rep.py','recovery_control.py','rescue_watchers.py'):write_file(rep+'/modal/'+name,(w/name).read_bytes())
  for name in ('fetch-error-trace.txt','call-state-check.json','blob-transport-check.json'):
   if (w/name).exists():store(name,(w/name).read_bytes())
  s['state']='recovery_preflight';save()
  cost=bill('recovery-before')
  forecast=Decimal(json.loads((w/'dev__budget-review.json').read_bytes())['conservative_forecast_45_usd'])
  rec['cost_gate']={'month_usd':str(cost),'forecast_45_usd':str(forecast),'sum_usd':str(cost+forecast),'pass':cost+forecast<=18}
  save()
  if cost>=20 or cost+forecast>18:raise RuntimeError('recovery cost gate closed')
  with modal.enable_output(),m.app.run(detach=True):
   rec['app_id']=m.app.app_id
   env=m.environment.remote();store('recovery-environment.json',json.dumps(env,indent=2))
   inventory=m.recovery_inventory.remote();store('recovery-inventory.json',json.dumps(inventory,indent=2))
   available={x['key'] for x in inventory['rescued'] if x['status'] in ('ok','excluded')}|set(inventory['bundles'])
   if not rec['collector_success']:
    key=next(iter(sorted(available)),None)
    if key is None:raise RuntimeError('no artifact available to verify corrected transport')
    d,subject=key.rsplit('-',1);subject=int(subject)
    original=next(x for x in old if (x['dataset'],x['subject'])==(d,subject))
    result=m.collect.remote(d,subject,original['attempt_start'])
    accept(result,{'stage':'collect','dataset':d,'subject':subject})
    rec['collector_success']=True;save()
   s['state']='recovering_results';save()
   while True:
    progressed=False
    for record in old+rec['calls']:
     if not record['received']:progressed=poll(record,record in old) or progressed
    inventory=m.recovery_inventory.remote();store('recovery-inventory.json',json.dumps(inventory,indent=2))
    available={x['key'] for x in inventory['rescued'] if x['status'] in ('ok','excluded')}|set(inventory['bundles'])
    pending_new=[x for x in rec['calls'] if not x['received']]
    ongoing_old=[x for x in old if not x['received']]
    for d,subject in FIXED:
     if (d,subject) in accepted:continue
     if any((x['dataset'],x['subject'])==(d,subject) and not x['received'] for x in old+rec['calls']):continue
     if any((x['dataset'],x['subject'])==(d,subject) for x in rec['exhausted']):continue
     key=d+'-'+str(subject)
     original=next((x for x in old if (x['dataset'],x['subject'])==(d,subject)),None)
     previous=[x for x in rec['calls'] if x['stage']=='analyze' and (x['dataset'],x['subject'])==(d,subject)]
     if key in available:
      if any(x['stage']=='collect' and (x['dataset'],x['subject'])==(d,subject) for x in rec['calls']):continue
      spawn('collect',d,subject,original['attempt_start'] if original else 1);progressed=True;continue
     if original and not previous:
      reason='two attempts exhausted; original container stopped before artifact rescue' if original['attempt_start']==2 else 'original internal retry count unavailable; further analysis held to protect two-attempt limit'
      rec['exhausted'].append({'dataset':d,'subject':subject,'reason':reason})
      s['blockers'].append('missing output; no further authorized attempt: '+key);save();continue
     start=(previous[-1]['attempt_start']+1 if previous else original['attempt_start']+1 if original else 1)
     if start>2:
      rec['exhausted'].append({'dataset':d,'subject':subject,'reason':'two attempts exhausted; original container stopped before artifact rescue'})
      s['blockers'].append('attempt budget exhausted; missing output: '+key);save();continue
     active=sum(x['stage']=='analyze' and not x['received'] for x in rec['calls'])+len(ongoing_old)
     if active>=20:continue
     if bill('recovery-submit-'+key)>=20:
      rec['cost_stopped']=True;s['blockers'].append('monthly $20 stop; no further submissions');save();break
     spawn('analyze',d,subject,start);progressed=True
    if rec.get('cost_stopped'):
     if not any(not x['received'] for x in old+rec['calls']):break
    elif all((d,subject) in accepted or any((x['dataset'],x['subject'])==(d,subject) for x in rec['exhausted']) for d,subject in FIXED) and not any(not x['received'] for x in old+rec['calls']):break
    if not progressed:time.sleep(45)
   s['state']='completed' if not s['blockers'] else 'completed_with_gaps'
 except Exception as e:
  s['state']='blocked';s['blockers'].append(type(e).__name__+': '+str(e)[:800]);print('BLOCKED '+type(e).__name__+' '+str(e)[:200],flush=True)
 finally:
  submitted_confirmations={(x['dataset'],x['subject']) for x in s['transfers'] if '/INDEPENDENT/' in x['destination']}
  submitted_confirmations.update((x['dataset'],x['subject']) for x in old)
  submitted_confirmations.update((x['dataset'],x['subject']) for x in rec['calls'] if x['stage']=='analyze')
  s['submitted_unique_confirmation_jobs']=len(submitted_confirmations)
  s['submitted']=len(submitted_confirmations)+2
  s['retrieved']=len({(x['dataset'],x['subject']) for x in s['transfers']})
  s['final_statuses']=statuses(rep)
  try:bill('after')
  except Exception as e:s['blockers'].append('final billing unavailable: '+type(e).__name__)
  outstanding=[x for x in old+rec['calls'] if not x['received']]
  if not outstanding:
   code='''import hashlib,json
from pathlib import Path
rr=RECORDS
for r in rr:
 raw=Path(r['destination']).read_bytes();assert len(raw)==r['bytes'] and hashlib.sha256(raw).hexdigest()==r['sha256']
print(json.dumps({'verified_transfer_count':len(rr),'confirmation_count':sum('/INDEPENDENT/' in r['destination'] for r in rr),'developer_count':sum('/dev/' in r['destination'] for r in rr)}))
'''.replace('RECORDS',repr(s['transfers']))
   store('pre-delete-transfer-check.json',ws(code))
   p=subprocess.run([sys.executable,'-B','-m','modal','volume','delete',m.VOLUME_NAME,'--yes'],capture_output=True)
   store('volume-delete.stdout',p.stdout);store('volume-delete.stderr',p.stderr);store('volume-delete.command.txt','modal volume delete '+m.VOLUME_NAME+' --yes\nrc='+str(p.returncode)+'\n');s['volume_delete_rc']=p.returncode
  else:s['blockers'].append('Volume retained: outstanding calls remain')
  save();print(json.dumps({'state':s['state'],'confirmation_retrieved':len(accepted),'month_usd':s.get('current_month_usd'),'volume_delete_rc':s.get('volume_delete_rc'),'blockers':s['blockers']}),flush=True)
 return 0 if s['state']=='completed' else 2
if __name__=='__main__':raise SystemExit(main())
