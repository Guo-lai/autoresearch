import os,pathlib,modal
APP='m1x-<run-id>'
app=modal.App(APP,include_source=True)
volume=modal.Volume.from_name('m15-ds003523',create_if_missing=True,version=2)
local=pathlib.Path(__file__).resolve().parent
image=(modal.Image.debian_slim(python_version='3.12.15')
       .pip_install_from_requirements(str(local/'requirements-runner.txt'))
       .env({'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1',
             'M15_CODE_ROOT':'/opt/m15','M15_VOLUME_ROOT':'/vol','PYTHONDONTWRITEBYTECODE':'1'})
       .add_local_dir(os.environ['M15_FROZEN_BUNDLE'],'/opt/m15',copy=True)
       .add_local_file(str(local/'safe_meta.py'),'/opt/launch/safe_meta.py',copy=True)) if modal.is_local() else modal.Image.debian_slim()

@app.function(image=image,volumes={'/vol':volume},memory=1024,cpu=1,timeout=3600,max_containers=12,retries=0)
def download(sub):
    volume.reload()
    import csv,json,hashlib,re,requests,time
    from urllib.parse import quote
    from pathlib import Path
    root=Path(os.environ['M15_VOLUME_ROOT']); code=Path(os.environ['M15_CODE_ROOT'])
    with (code/'admission/ds003523-1.1.0-confirm-files.tsv').open() as source:
        rows=[r for r in csv.DictReader(source,delimiter='\t') if r['path'].startswith(sub+'/')]
    assert len(rows)==24
    client=requests.Session()
    # The immutable 1.1.0 manifest pins the identity of every byte, including
    # non-annex blobs. S3 is transport; latest-object content is accepted only
    # when its full content hash matches that frozen snapshot identity.
    hashes=[]; errors=[]
    def checks(p,row):
        if not p.is_file() or p.stat().st_size!=int(row['size']): raise ValueError('byte size mismatch')
        h=hashlib.sha256(); md=hashlib.md5(); git=hashlib.sha1(); git.update(('blob '+row['size']+'\0').encode())
        with p.open('rb') as f:
            while chunk:=f.read(4*1024*1024): h.update(chunk); md.update(chunk); git.update(chunk)
        if Path(row['path']).suffix in ('.set','.fdt'):
            expected=re.search(r'MD5E-s\d+--([a-f0-9]{32})\.',row['id']).group(1)
            if md.hexdigest()!=expected: raise ValueError('MD5E mismatch')
        elif git.hexdigest()!=row['id']: raise ValueError('snapshot git blob mismatch')
        return h.hexdigest()
    for row in rows:
        p=root/'data/ds003523'/row['path']; p.parent.mkdir(parents=True,exist_ok=True)
        good=False
        if p.exists():
            try: digest=checks(p,row); good=True
            except Exception: pass
        for attempt in range(2):
            if good: break
            try:
                url='https://s3.amazonaws.com/openneuro.org/ds003523/'+quote(row['path'],safe='/')
                tmp=p.with_suffix(p.suffix+'.download')
                with client.get(url,stream=True,timeout=(30,180)) as res:
                    res.raise_for_status()
                    with tmp.open('wb') as target:
                        for chunk in res.iter_content(4*1024*1024): target.write(chunk)
                digest=checks(tmp,row)
                tmp.replace(p); good=True
            except Exception as e:
                if attempt==1: errors.append({'path':row['path'],'error':str(e)})
        if good: hashes.append(f'{digest}  ds003523/{row["path"]}')
    folder=root/'manifests'; folder.mkdir(exist_ok=True)
    (folder/(sub+'.sha256')).write_text('\n'.join(hashes)+ ('\n' if hashes else ''))
    result={'sub':sub,'status':'data_error' if errors else 'ready','files':len(hashes),'errors':errors,'snapshot':'1.1.0','transport':'OpenNeuro public S3, frozen MD5E/git-blob identity verified'}
    (folder/(sub+'.json')).write_text(json.dumps(result,indent=2)); volume.commit()
    return result

@app.function(image=image,volumes={'/vol':volume},memory=2048,cpu=1,block_network=True,timeout=3600,max_containers=20,retries=0)
def analyze(sub,ses):
    volume.reload()
    import sys,json,hashlib,subprocess,platform,importlib.metadata,time
    from pathlib import Path
    sys.path.insert(0,'/opt/launch'); from safe_meta import metadata
    code=Path(os.environ['M15_CODE_ROOT']); root=Path(os.environ['M15_VOLUME_ROOT'])
    frozen=json.loads((code/'FROZEN.json').read_text())
    bad=[k for k,v in frozen['sha256'].items() if hashlib.sha256((code/k).read_bytes()).hexdigest()!=v]
    if bad: return {'kind':'frozen_mismatch','files':bad,'result_written':False}
    ready=json.loads((root/'manifests'/(sub+'.json')).read_text())
    if ready['status']!='ready': return {'kind':'data_error','result_written':False}
    os.chdir(code); sys.path.insert(0,str(code)); import formal
    versions={k:importlib.metadata.version(k) for k in ['mne','scikit-learn','numpy','scipy','pymatreader','eeglabio']}
    versions['python']=platform.python_version(); print(json.dumps({'versions':versions,'frozen_checked':len(frozen['sha256'])}))
    out=root/'out/ds003523'/f'{sub}_{ses}.json'
    def valid():
        if not out.is_file(): return None
        meta=metadata(out.read_bytes())
        assert (meta.get('dataset'),meta.get('subject'),meta.get('session'),meta.get('drop_run'))==('ds003523',sub,ses,None)
        assert meta.get('status') in ('done','excluded','failed') and meta.get('fingerprint')==formal.fingerprint()
        assert meta.get('R_REPS')==formal.K.R_REPS and meta.get('N_PERM')==formal.K.N_PERM
        return meta
    meta=valid()
    rc=0; start=time.monotonic(); stderr=''
    if meta is None:
        process=subprocess.run([sys.executable,'formal.py','run','ds003523',sub,ses,str(root/'data/ds003523'),str(root/'out')],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True)
        rc=process.returncode; stderr=process.stderr if rc else ''; meta=valid()
    evidence={'kind':'result' if meta else 'system_error','result_written':meta is not None,'sub':sub,'ses':ses,
              'metadata':meta,'returncode':rc,'error':stderr,'versions':versions,'frozen_checked':len(frozen['sha256']),
              'seconds':time.monotonic()-start,'sha256':hashlib.sha256(out.read_bytes()).hexdigest() if meta else None}
    audit=root/'audit'; audit.mkdir(exist_ok=True)
    (audit/f'{sub}_{ses}.json').write_text(json.dumps(evidence,indent=2)); volume.commit()
    return evidence
