import sys,json,hashlib,pathlib,subprocess,shutil
m=pathlib.Path(sys.argv[1]); work=pathlib.Path(sys.argv[2])
f=json.loads((m/'FROZEN.json').read_text())
checks={k:hashlib.sha256((m/k).read_bytes()).hexdigest()==v for k,v in f['sha256'].items()}
print(json.dumps({'frozen':checks,'all_ok':all(checks.values())}))
if not all(checks.values()): sys.exit(3)
(m/'modal').mkdir(exist_ok=True)
(m/'modal'/'frozen-local-check.json').write_text(json.dumps(checks,indent=2))
bundle=work/'frozen'; bundle.mkdir(exist_ok=True)
for k in ['FROZEN.json',*f['sha256']]:
    dest=bundle/k; dest.parent.mkdir(exist_ok=True,parents=True); shutil.copyfile(m/k,dest)
print('confirm',json.loads((m/'SUBJECT_LISTS.json').read_text())['ds003523']['confirm'])
print('containers',subprocess.check_output(['docker','ps','--format','{{.Names}}'],text=True))
