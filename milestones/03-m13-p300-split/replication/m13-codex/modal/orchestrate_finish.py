"""Finish only after every submitted analysis is terminal; never kill local processes."""
import argparse,json,subprocess,sys,time
from pathlib import Path
import modal,psutil
from modal_control import write_file

ap=argparse.ArgumentParser();ap.add_argument('--work-root',required=True);ap.add_argument('--rep-root',required=True);ap.add_argument('--report',required=True);a=ap.parse_args()
w=Path(a.work_root);rep=a.rep_root.rstrip('/');log=rep+'/logs-confirm/modal-rest'
initial=json.loads((w/'progress.json').read_bytes())
if initial.get('volume_delete_rc')==0:
 assert all(x['received'] for x in initial.get('recovery',{}).get('calls',[]))
 p=subprocess.run([sys.executable,'-B',str(w/'finalize_m13.py'),'--work-root',str(w),'--rep-root',rep,'--report',a.report],capture_output=True)
 (w/'final-report.stdout').write_bytes(p.stdout);(w/'final-report.stderr').write_bytes(p.stderr)
 print(p.stdout.decode(errors='replace'),flush=True)
 if p.returncode:raise RuntimeError('final report failed; inspect final-report.stderr')
 print('FINAL_REPORT_READY '+a.report,flush=True)
 raise SystemExit(0)
while True:
 s=json.loads((w/'progress.json').read_bytes());rec=s.get('recovery',{})
 new=rec.get('calls',[])
 if new and all(x['received'] for x in new):
  terminal=True
  for record in s['resume']['calls']:
   if record['stage']!='analysis':continue
   graph=modal.FunctionCall.from_id(record['call_id']).get_call_graph()
   if not graph or any(int(node.status)==0 for node in graph):terminal=False;break
  if terminal:break
 time.sleep(45)

# The live older controller confuses serialized remote TimeoutError with polling.
# With all actual analysis terminal, stop only its own already-idle Modal app.
app_id=rec['app_id']
cmd=[sys.executable,'-B','-m','modal','app','stop',app_id]
p=subprocess.run(cmd,capture_output=True)
for suffix,raw in [('command.txt',('modal app stop '+app_id+'\nrc='+str(p.returncode)+'\n').encode()),('stdout.txt',p.stdout),('stderr.txt',p.stderr)]:
 name='orchestration-app-stop.'+suffix;(w/name).write_bytes(raw);write_file(log+'/'+name,raw)
if p.returncode:raise RuntimeError('could not stop own completed Modal app')
pid=int((w/'recovery-controller.pid').read_text().strip())
deadline=time.monotonic()+180
while psutil.pid_exists(pid) and time.monotonic()<deadline:time.sleep(5)
if psutil.pid_exists(pid):raise RuntimeError('old controller did not exit; no duplicate controller started')
s=json.loads((w/'progress.json').read_bytes())
(w/'progress-before-final-reconnect.json').write_bytes((w/'progress.json').read_bytes())
s['recovery'].setdefault('orchestration_history',[]).append({'action':'gracefully stopped own Modal app after all analysis call graphs terminal; no local process killed','app_id':app_id,'prior_blockers':s['blockers']})
s['blockers']=['missing output; no further authorized attempt: '+x['dataset']+'-'+str(x['subject']) for x in s['recovery']['exhausted']]
s['state']='final_reconnecting';s.pop('final_statuses',None)
(w/'progress.json').write_text(json.dumps(s,indent=2))
p=subprocess.run([sys.executable,'-B',str(w/'recovery_control.py'),'--work-root',str(w),'--rep-root',rep],capture_output=True)
(w/'final-controller.stdout').write_bytes(p.stdout);(w/'final-controller.stderr').write_bytes(p.stderr)
print('corrected final controller rc='+str(p.returncode),flush=True)
s=json.loads((w/'progress.json').read_bytes())
if s.get('volume_delete_rc')!=0:raise RuntimeError('Volume not deleted; preserve current state and investigate')
p=subprocess.run([sys.executable,'-B',str(w/'finalize_m13.py'),'--work-root',str(w),'--rep-root',rep,'--report',a.report],capture_output=True)
(w/'final-report.stdout').write_bytes(p.stdout);(w/'final-report.stderr').write_bytes(p.stderr)
print(p.stdout.decode(errors='replace'),flush=True)
if p.returncode:raise RuntimeError('final report failed; inspect final-report.stderr')
print('FINAL_REPORT_READY '+a.report,flush=True)
