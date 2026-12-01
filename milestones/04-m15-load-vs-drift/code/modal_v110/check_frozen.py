import hashlib,json,os,platform,importlib.metadata
from pathlib import Path
class FrozenMismatch(RuntimeError): pass
def check():
    code=Path(os.environ['M15_CODE_ROOT'])
    raw=(code/'FROZEN_v1.10.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=os.environ['M15_FROZEN_MANIFEST_SHA256']: raise FrozenMismatch('FROZEN_v1.10.json manifest SHA256 differs')
    frozen=json.loads(raw)
    bad=[p for p,h in frozen['sha256'].items() if not (code/p).is_file() or hashlib.sha256((code/p).read_bytes()).hexdigest()!=h]
    if bad: raise FrozenMismatch('Frozen file SHA256 mismatch: '+', '.join(bad))
    if len(frozen['sha256'])!=26: raise FrozenMismatch('Expected 26 frozen files')
    return {'checked':len(frozen['sha256']),'manifest_sha256':hashlib.sha256(raw).hexdigest(),'all_ok':True}
if __name__=='__main__':
    print(json.dumps({'frozen':check(),'versions':{p:importlib.metadata.version(p) for p in ['mne','numpy','scipy','scikit-learn','pymatreader']},'python':platform.python_version()}))
