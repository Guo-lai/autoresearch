import pathlib,subprocess,sys,json,decimal,datetime
w=pathlib.Path(sys.argv[1]); now=datetime.datetime.now(datetime.timezone.utc).isoformat()
def cli(args):
    r=subprocess.run([sys.executable,'-m','modal',*args],capture_output=True,text=True)
    if r.returncode: raise RuntimeError(r.stderr)
    return json.loads(r.stdout)
bills=cli(['billing','report','--for','this month','--json'])
apps=cli(['app','list','--json']); vols=cli(['volume','list','--json'])
(w/'billing-latest.json').write_text(json.dumps(bills,indent=2))
state=json.loads((w/'state.json').read_text()); state['month_cost']=str(sum((decimal.Decimal(x['cost']) for x in bills),decimal.Decimal(0))); state['billing_utc']=now
state['task_cost_reported']=str(sum((decimal.Decimal(x['cost']) for x in bills if x.get('description')=='m1x-<run-id>'),decimal.Decimal(0)))
(w/'state.json').write_text(json.dumps(state,indent=2))
inventory={'utc':now,'apps':apps,'volumes':vols,'month_cost':state['month_cost'],'task_cost_reported':state['task_cost_reported']}
(w/'external-final.json').write_text(json.dumps(inventory,indent=2)); print(json.dumps(inventory,indent=2))
