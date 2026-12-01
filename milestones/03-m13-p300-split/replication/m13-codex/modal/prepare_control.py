"""Export allowlisted small files from WSL; never read local EEG datasets."""
import argparse, hashlib, json, re, subprocess, sys
from pathlib import Path
from modal_control import FIXED, DEV, statuses, ws

def select_hashes(texts):
    expected={}
    for text in texts:
        for line in text.splitlines():
            sha,path=line.split(None,1);rel=path.strip().split('/data/mne_data/',1)[1]
            match=None
            for prefix,dataset,pattern in [
                ('MNE-braininvaders2013-data/','BI2013a',r'/subject_(\d+)/'),
                ('MNE-llp-data/','Huebner2017',r'/subject(\d+)/'),
                ('MNE-lee2019-erp-data/','Lee2019_ERP',r'/s(\d+)/')]:
                if rel.startswith(prefix):match=(dataset,int(re.search(pattern,rel)[1]));break
            if match in FIXED+DEV:expected.setdefault(match[0]+'-'+str(match[1]),[]).append([rel,sha])
    for d,s in FIXED+DEV:
        if not expected.get(d+'-'+str(s)):raise ValueError('no expected hashes for '+d+'-'+str(s))
    return expected

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--work-root',required=True);ap.add_argument('--rep-root',required=True);ap.add_argument('--manifest-root',required=True)
    a=ap.parse_args();W=Path(a.work_root).resolve();P=W/'payload';P.mkdir(parents=True,exist_ok=True)
    R=a.rep_root.rstrip('/');H=a.manifest_root.rstrip('/')
    for name,src in [('rep_audit.py',R+'/rep_audit.py'),('MANIFEST.json',R+'/MANIFEST.json'),('portable_launch.py',R+'/logs-confirm/portable_launch.py'),('PREREGISTRATION.md',H+'/PREREGISTRATION.md'),('others.sha256',H+'/others.sha256'),('lee2019_erp.sha256',H+'/lee2019_erp.sha256')]:
        raw=ws('from pathlib import Path;import sys;sys.stdout.buffer.write(Path('+repr(src)+').read_bytes())')
        if (P/name).exists() and (P/name).read_bytes()!=raw:raise RuntimeError('existing payload differs; use a fresh work root')
        (P/name).write_bytes(raw)
    hashes={n:hashlib.sha256((P/n).read_bytes()).hexdigest() for n in ('rep_audit.py','MANIFEST.json','portable_launch.py','PREREGISTRATION.md')}
    manifest=json.loads((P/'MANIFEST.json').read_bytes())
    assert hashes['rep_audit.py']==manifest['files']['rep_audit.py']['sha256']
    assert hashes['PREREGISTRATION.md']=='ed0ed0aec0be3f5bfd1e936ab4806ae442b1ba085ef6096d338595e5771df542'
    (P/'expected.json').write_text(json.dumps(select_hashes([(P/n).read_text() for n in ('others.sha256','lee2019_erp.sha256')]),indent=2))
    (W/'frozen-hashes.json').write_text(json.dumps(hashes,indent=2))
    (W/'initial-status.json').write_text(json.dumps(statuses(R),indent=2))
    before=W/'billing-before.stdout'
    if not before.exists():
        p=subprocess.run([sys.executable,'-m','modal','billing','report','--for','this month','--json'],capture_output=True)
        before.write_bytes(p.stdout);(W/'billing-before.stderr').write_bytes(p.stderr)
        if p.returncode:raise RuntimeError('baseline bill query failed')
    for name in ('modal_rep.py','modal_control.py'):
        src=Path(__file__).with_name(name);dest=W/name
        if src.resolve()!=dest.resolve():dest.write_bytes(src.read_bytes())
    print('prepared 45 fixed jobs and 2 isolated development jobs; no local analysis or EEG upload')

if __name__=='__main__':main()
