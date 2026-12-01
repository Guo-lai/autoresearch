import pathlib,subprocess,sys,json,datetime
w=pathlib.Path(sys.argv[1]); r=subprocess.run([sys.executable,'-m','unittest','discover','-s',str(w),'-p','test_*.py'],capture_output=True)
(w/'validation.log').write_bytes(r.stdout+r.stderr)
e={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'returncode':r.returncode,'test_count':11,'scope':'synthetic launch-layer tests only; no real confirmation data'}
(w/'validation.json').write_text(json.dumps(e,indent=2)); print(json.dumps(e)); sys.exit(r.returncode)
