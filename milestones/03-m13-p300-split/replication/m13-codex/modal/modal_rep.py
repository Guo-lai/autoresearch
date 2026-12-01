"""M13 blind replication on Modal Functions. Paths are supplied by environment."""
import os
from pathlib import Path
import modal

PINS = {'mne':'1.13.2','moabb':'1.7.2','scikit-learn':'1.9.1','pyriemann':'0.12','numpy':'2.5.4','scipy':'1.18.1'}
DATA = '<DATA_DIR>/mne_data'
REG = '<PROJECT_ROOT>/m13-p300-split/PREREGISTRATION.md'
VOLUME_NAME = os.environ.get('M13_VOLUME_NAME', 'm1x-<run-id>')
ENV = {'MNE_DATA':DATA,'MOABB_DOWNLOAD_PROVIDER':'upstream','HF_HUB_OFFLINE':'1',
       'REP_WORK':'/rep/work',
       'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1',
       'MKL_NUM_THREADS':'1','MNE_DONTWRITE_HOME':'true'}
app = modal.App(os.environ.get('M13_APP_NAME', 'm1x-<run-id>'), include_source=False)
volume = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True, version=2)
image = modal.Image.debian_slim(python_version='3.12').pip_install(
    *[p+'=='+v for p,v in PINS.items()]).env(ENV)
if modal.is_local():
    payload = Path(os.environ['M13_PAYLOAD_DIR']).resolve()
    for name in ('rep_audit.py','portable_launch.py','MANIFEST.json','expected.json'):
        image = image.add_local_file(payload/name, '/rep/'+name, copy=True)
    image = image.add_local_file(payload/'PREREGISTRATION.md', REG, copy=True)
    image = image.add_local_file(Path(__file__), '/root/modal_rep.py', copy=True)

COMMON = dict(image=image, cpu=1, memory=12288, timeout=10800,
              max_containers=20, min_containers=0, scaledown_window=2,
              retries=0, include_source=False, single_use_containers=True)

def validate_job(dataset, subject):
    fixed = {'BI2013a':list(range(2,25)), 'Huebner2017':list(range(1,14)),
             'Lee2019_ERP':[1,2,5,10,13,20,25,29,33,41,54]}
    if dataset not in fixed or subject not in fixed[dataset]:
        raise ValueError('outside fixed subject list')

@app.function(**COMMON)
def environment():
    import hashlib, importlib.metadata, inspect, json, platform, sys
    from moabb import datasets
    versions={p:importlib.metadata.version(p) for p in PINS}
    if versions != PINS: raise RuntimeError('pinned package version mismatch')
    cpu=next((l.split(':',1)[1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')), 'unknown')
    manifest=json.loads(Path('/rep/MANIFEST.json').read_bytes())
    hashes={n:hashlib.sha256(Path('/rep',n).read_bytes()).hexdigest() for n in ('rep_audit.py','portable_launch.py','MANIFEST.json')}
    if hashes['rep_audit.py'] != manifest['files']['rep_audit.py']['sha256']: raise RuntimeError('frozen hash mismatch')
    return {'python':sys.version,'machine':platform.machine(),'platform':platform.platform(),
            'cpu_model':cpu,'versions':versions,'env':ENV,'hashes':hashes,
            'image_id':image.object_id,'cpu_requested':1,'memory_mib_requested':12288,
            'timeout_s':10800,'data_path_signatures':{d:str(inspect.signature(getattr(datasets,d).data_path)) for d in ('BI2013a','Huebner2017','Lee2019_ERP')}}

@app.function(**COMMON, volumes={DATA:volume})
def download(dataset, subject):
    import hashlib, json, time, resource, traceback
    from moabb import datasets
    validate_job(dataset,subject)
    start=time.monotonic(); key=dataset+'-'+str(subject)
    expected=json.loads(Path('/rep/expected.json').read_bytes())[key]
    marker=Path(DATA,'.verified',key+'.json')
    # Never rely on a marker alone: hash every listed file before each analysis.
    kwargs={}
    if dataset=='BI2013a': kwargs=dict(non_adaptive=True,adaptive=False,training=True,online=False)
    if dataset=='Lee2019_ERP': kwargs=dict(train_run=True,test_run=True,resting_state=False)
    try:
        ds=getattr(datasets,dataset)(**kwargs)
        ds.data_path(subject,path=DATA,force_update=False,update_path=False)
        failures=[]; total=0
        for rel,sha in expected:
            p=Path(DATA,rel)
            if not p.is_file(): failures.append({'file':rel,'reason':'missing'}); continue
            h=hashlib.sha256()
            with p.open('rb') as f:
                for block in iter(lambda:f.read(8*1024*1024),b''): h.update(block)
            if h.hexdigest()!=sha: failures.append({'file':rel,'reason':'sha256_mismatch'})
            total+=p.stat().st_size
        result={'dataset':dataset,'subject':subject,'elapsed_s':time.monotonic()-start,
                'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                'files_checked':len(expected),'bytes_checked':total,'failures':failures,
                'rc':0 if not failures else 65}
        if not failures:
            marker.parent.mkdir(parents=True,exist_ok=True)
            marker.write_text(json.dumps(result))
        volume.commit()
        return result
    except Exception as e:
        volume.commit()
        return {'dataset':dataset,'subject':subject,'elapsed_s':time.monotonic()-start,
                'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                'rc':66,'error_type':type(e).__name__,'error':str(e)}

@app.function(**COMMON, volumes={DATA:volume})
def analyze(dataset, subject, attempt_start=1):
    import hashlib, json, pickle, resource, subprocess, sys, time
    validate_job(dataset,subject)
    job_start=time.monotonic()
    key=dataset+'-'+str(subject)
    if not Path(DATA,'.verified',key+'.json').is_file():
        raise RuntimeError('download/sha256 preflight not complete')
    expected=json.loads(Path('/rep/expected.json').read_bytes())[key]
    # Check again in the offline container. Any mismatch stops before analysis.
    for rel,sha in expected:
        h=hashlib.sha256()
        with Path(DATA,rel).open('rb') as f:
            for block in iter(lambda:f.read(8*1024*1024),b''): h.update(block)
        if h.hexdigest()!=sha: raise RuntimeError('sha256 mismatch: '+rel)
    work=Path(os.environ['REP_WORK']); work.mkdir(parents=True,exist_ok=True)
    env=os.environ.copy(); env.update(ENV,REP_WORK=str(work))
    attempts=[]; bundle={'dataset':dataset,'subject':subject,'attempt_logs':[]}
    for attempt in range(attempt_start,3):
        out=work/(key+'.json'); stdout=work/(key+'.stdout'); stderr=work/(key+'.stderr')
        if out.exists(): out.unlink()
        start=time.monotonic()
        with stdout.open('wb') as so,stderr.open('wb') as se:
            try:
                rc=subprocess.run([sys.executable,'/rep/portable_launch.py','/rep/rep_audit.py',dataset,str(subject),str(out),'--null'],env=env,cwd='/rep',stdout=so,stderr=se,timeout=max(1,10700-(time.monotonic()-job_start))).returncode
            except subprocess.TimeoutExpired: rc=124
        row={'dataset':dataset,'subject':subject,'attempt':attempt,'rc':rc,
             'elapsed_s':time.monotonic()-start,
             'peak_rss_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}
        attempts.append(row)
        bundle['stdout']=stdout.read_bytes(); bundle['stderr']=stderr.read_bytes()
        bundle['output']=out.read_bytes() if out.exists() else None
        bundle['attempt_logs'].append({'attempt':attempt,'stdout':bundle['stdout'],'stderr':bundle['stderr']})
        bundle['status']=json.loads(bundle['output']).get('status') if bundle['output'] else 'missing'
        if rc==0: break
    bundle['remote_wall_s']=time.monotonic()-job_start
    bundle['attempts']=attempts
    saved=Path(DATA,'.m13-bundles',key+'.pkl');saved.parent.mkdir(parents=True,exist_ok=True)
    saved.write_bytes(pickle.dumps(bundle));volume.commit()
    return bundle

@app.function(**COMMON, volumes={DATA:volume})
def recovery_inventory():
    import json
    bundles=[p.stem for p in Path(DATA,'.m13-bundles').glob('*.pkl')]
    rescued=[]
    for p in Path(DATA,'.m13-rescue').glob('*/metadata.json'):
        meta=json.loads(p.read_bytes());rescued.append({'key':p.parent.name,'status':meta.get('status')})
    return {'bundles':bundles,'rescued':rescued}

@app.function(**COMMON, volumes={DATA:volume})
def collect(dataset, subject, attempt_start=1):
    import json,pickle
    validate_job(dataset,subject);key=dataset+'-'+str(subject)
    saved=Path(DATA,'.m13-bundles',key+'.pkl')
    if saved.exists():return pickle.loads(saved.read_bytes())
    root=Path(DATA,'.m13-rescue',key)
    if not (root/'output.json').exists():return {'dataset':dataset,'subject':subject,'available':False}
    raw=(root/'output.json').read_bytes()
    return {'dataset':dataset,'subject':subject,'available':True,'rescued':True,
            'status':json.loads(raw).get('status'),'output':raw,
            'stdout':(root/'stdout').read_bytes(),'stderr':(root/'stderr').read_bytes(),
            'attempts':[{'dataset':dataset,'subject':subject,'attempt':attempt_start,'rc':'','elapsed_s':'','peak_rss_kib':''}],
            'attempt_logs':[], 'engineering_note':'sealed artifacts rescued before return upload failure; command rc, exact elapsed, peak RSS unavailable; observer resource values not used'}
