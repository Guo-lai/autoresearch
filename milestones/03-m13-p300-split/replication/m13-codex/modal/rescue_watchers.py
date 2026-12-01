"""Copy already-running jobs' sealed artifacts before container teardown."""
import concurrent.futures,json,subprocess,sys
from pathlib import Path
w=Path(__file__).parent
rows=json.loads((w/'containers-recovery.json').read_text(encoding='utf-8-sig'))
code=r'''
import ctypes,json,os,select,struct,time
from pathlib import Path
import modal
work=Path('/rep/work');root=Path('<DATA_DIR>/mne_data/.m13-rescue')
deadline=time.monotonic()+10800
while not work.exists() and time.monotonic()<deadline:time.sleep(.1)
keys=[p.stem for p in work.glob('*.stdout')]
if len(keys)!=1:raise RuntimeError('one active job expected')
key=keys[0];dest=root/key;dest.mkdir(parents=True,exist_ok=True)
def resources():
 out={}
 for p in Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:
   cmd=(p/'cmdline').read_bytes()
   if b'/rep/portable_launch.py' not in cmd.split(bytes([0])):continue
   stat=(p/'stat').read_text().split();status=(p/'status').read_text().splitlines()
   out={'elapsed_s_observed':float(Path('/proc/uptime').read_text().split()[0])-int(stat[21])/os.sysconf('SC_CLK_TCK'),'peak_rss_kib_observed':int(next(l.split()[1] for l in status if l.startswith('VmHWM:')))}
  except (FileNotFoundError,StopIteration):pass
 return out
libc=ctypes.CDLL(None,use_errno=True);fd=libc.inotify_init1(os.O_NONBLOCK)
assert fd>=0
assert libc.inotify_add_watch(fd,str(work).encode(),0x8|0x80)>=0
def save():
 p=work/(key+'.json')
 if not p.exists():return False
 raw=p.read_bytes()
 try:status=json.loads(raw).get('status')
 except json.JSONDecodeError:return False
 meta={'key':key,'status':status,'analysis_rc':None,'method':'inotify closed-output rescue; command rc and exact elapsed unavailable',**resources()}
 for suffix in ('json','stdout','stderr'):
  src=work/(key+'.'+suffix)
  if src.exists():(dest/('output.json' if suffix=='json' else suffix)).write_bytes(src.read_bytes())
 (dest/'metadata.json').write_text(json.dumps(meta))
 modal.Volume.from_name('m1x-<run-id>').commit()
 print(json.dumps({'rescued':key,'status':status}),flush=True)
 return status in ('ok','excluded')
if save():raise SystemExit(0)
while time.monotonic()<deadline:
 if not select.select([fd],[],[],.5)[0]:continue
 data=os.read(fd,65536);offset=0
 while offset<len(data):
  wd,mask,cookie,length=struct.unpack_from('iIII',data,offset);offset+=16
  name=data[offset:offset+length].split(b'\0',1)[0].decode();offset+=length
  if name==key+'.json' and save():raise SystemExit(0)
raise RuntimeError('watch timeout')
'''
def run(item):
 p=subprocess.run([sys.executable,'-B','-m','modal','container','exec','--no-pty',item['container_id'],'--','python','-c',code],capture_output=True)
 result={'container_id':item['container_id'],'rc':p.returncode,'stdout':p.stdout.decode(errors='replace'),'stderr':p.stderr.decode(errors='replace')}
 (w/('rescue-'+item['container_id']+'.json')).write_text(json.dumps(result,indent=2))
 print(json.dumps(result),flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:list(pool.map(run,rows))
