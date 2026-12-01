"""Synthetic analysis launch checks; formal.py is mocked and frozen code is never run locally."""
import ast,hashlib,json,os,pathlib,sys,tempfile,types,unittest
from unittest.mock import patch
import check_frozen
BASE=pathlib.Path(__file__).parent
tree=ast.parse((BASE/'app.py').read_text()); fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='analyze'); fn.decorator_list=[]
class Volume:
    def __init__(self): self.commits=0
    def reload(self): pass
    def commit(self): self.commits+=1
class Tests(unittest.TestCase):
    def case(self,existing=None,produced=None,bad_frozen=False,data_error=False,fatal=False):
        with tempfile.TemporaryDirectory(dir=BASE,prefix='synthetic-analysis-') as folder:
            root=pathlib.Path(folder); code=root/'code'; code.mkdir(); (code/'dummy').write_bytes(b'frozen')
            (code/'FROZEN.json').write_text(json.dumps({'sha256':{'dummy':'wrong' if bad_frozen else hashlib.sha256(b'frozen').hexdigest()}}))
            vol=root/'vol'; (vol/'manifests').mkdir(parents=True)
            (vol/'manifests/sub-test.json').write_text(json.dumps({'status':'data_error' if data_error else 'ready'}))
            result=vol/'out/ds003523/sub-test_ses-01.json'
            def rec(status): return {'dataset':'ds003523','subject':'sub-test','session':'ses-01','drop_run':None,'status':status,'fingerprint':'fixture','R_REPS':20,'N_PERM':100,'unread_score':'synthetic'}
            if existing:
                result.parent.mkdir(parents=True); result.write_text(json.dumps(rec(existing)))
            formal=types.ModuleType('formal'); formal.fingerprint=lambda:'fixture'; formal.K=types.SimpleNamespace(R_REPS=20,N_PERM=100)
            def run(*a,**kw):
                if produced:
                    result.parent.mkdir(parents=True,exist_ok=True); result.write_text(json.dumps(rec(produced)))
                return types.SimpleNamespace(returncode=0 if produced else 1,stderr='JobError: unexpected channel-set failure for synthetic' if fatal else 'synthetic system failure')
            volume=Volume(); scope={'os':os,'volume':volume}; exec(compile(ast.Module(body=[fn],type_ignores=[]),'analysis_under_test','exec'),scope)
            cwd=os.getcwd()
            try:
                with patch.dict(sys.modules,{'formal':formal}),patch.dict(os.environ,{'M15_CODE_ROOT':str(code),'M15_VOLUME_ROOT':str(vol),'M15_LAUNCH_ROOT':str(BASE)}),patch('check_frozen.check',side_effect=check_frozen.FrozenMismatch('synthetic mismatch') if bad_frozen else None,return_value={'checked':26}),patch('subprocess.run',side_effect=run) as process,patch('importlib.metadata.version',return_value='synthetic'):
                    out=scope['analyze']('sub-test','ses-01')
                    count=process.call_count
            finally: os.chdir(cwd)
            return out,count,volume.commits
    def test_frozen_mismatch_never_runs(self):
        out,n,_=self.case(bad_frozen=True); self.assertEqual((out['kind'],n),('frozen_mismatch',0))
    def test_data_error_never_runs(self):
        out,n,_=self.case(data_error=True); self.assertEqual((out['kind'],n),('data_error',0))
    def test_done_excluded_failed_all_skipped(self):
        for status in ['done','excluded','failed','unreadable']:
            out,n,commits=self.case(existing=status); self.assertEqual((out['kind'],n,commits),('result',0,1))
    def test_written_excluded_is_final(self):
        out,n,commits=self.case(produced='excluded'); self.assertEqual((out['metadata']['status'],n,commits),('excluded',1,1))
    def test_no_result_is_system_error(self):
        out,n,commits=self.case(); self.assertEqual((out['kind'],out['result_written'],n,commits),('system_error',False,1,1))
    def test_fatal_channel_stop_signal(self):
        out,n,commits=self.case(fatal=True); self.assertEqual((out['kind'],out['result_written'],n,commits),('fatal_channel_set',False,1,1))
    def test_written_unreadable_is_final(self):
        out,n,commits=self.case(produced='unreadable'); self.assertEqual((out['metadata']['status'],n,commits),('unreadable',1,1))
if __name__=='__main__': unittest.main()
