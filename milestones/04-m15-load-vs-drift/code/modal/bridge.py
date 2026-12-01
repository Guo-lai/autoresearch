"""All WSL project writes go through wsl -e bash -lc, never a mounted raw dataset."""
import pathlib,sys,shutil,json,hashlib,datetime
m=pathlib.Path(sys.argv[1]); w=pathlib.Path(sys.argv[2]); action=sys.argv[3]
if action=='sync':
    for name in ['modal_calls.json','attempts.tsv','state.json','PROGRESS.md','billing-before.json','billing-latest.json','deployment.json','control.py','app.py','bridge.py','safe_meta.py','verification.json']:
        if (w/name).exists(): shutil.copyfile(w/name,m/'modal'/name)
elif action=='deliver':
    st=json.loads((w/'state.json').read_text()); checked={}
    for row in st['calls']:
        if row['kind']!='analyze' or row.get('outcome',{}).get('kind')!='result': continue
        src=w/'retrieved'/f'{row["sub"]}_{row["ses"]}.json'; dst=m/'formal/ds003523'/src.name
        dst.parent.mkdir(exist_ok=True,parents=True)
        digest=hashlib.sha256(src.read_bytes()).hexdigest(); assert digest==row['outcome']['sha256']
        if dst.exists(): assert hashlib.sha256(dst.read_bytes()).hexdigest()==digest
        else: shutil.copyfile(src,dst)
        assert hashlib.sha256(dst.read_bytes()).hexdigest()==digest
        checked[src.name]=digest
    manifest=w/'merged.sha256'
    if manifest.exists():
        dest=m/'admission/ds003523-1.1.0-confirm.sha256'; shutil.copyfile(manifest,dest)
        assert dest.read_bytes()==manifest.read_bytes()
    frozen=json.loads((m/'FROZEN.json').read_text())
    assert all(hashlib.sha256((m/k).read_bytes()).hexdigest()==v for k,v in frozen['sha256'].items())
    check={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'result_files':len(checked),'result_sha256':checked,'frozen_checked':len(frozen['sha256']),'manifest_lines':len(manifest.read_text().splitlines()) if manifest.exists() else 0,'manifest_sha256':hashlib.sha256(manifest.read_bytes()).hexdigest() if manifest.exists() else None}
    (w/'verification.json').write_text(json.dumps(check,indent=2)); shutil.copyfile(w/'verification.json',m/'modal/verification.json')
    print(json.dumps({'result_files':len(checked),'manifest_lines':check['manifest_lines'],'frozen_checked':len(frozen['sha256'])}))
