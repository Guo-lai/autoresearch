import unittest,hashlib,json,os,tempfile,pathlib,ast
from unittest.mock import patch
from policy import stop_reason,FINAL_STATUSES
from check_frozen import check,FrozenMismatch
BASE=pathlib.Path(__file__).parent
class Tests(unittest.TestCase):
 def row(self,attempt=1,**out):return {'kind':'analyze','sub':'synthetic','ses':'ses-01','attempt':attempt,'outcome':out}
 def test_all_four_results_never_retry_stop(self):
  for status in FINAL_STATUSES:self.assertIsNone(stop_reason(self.row(3,kind='result',result_written=True,metadata={'status':status},returncode=1,error='JobError: unexpected channel-set failure')))
 def test_fatal_stops_first_attempt(self):self.assertIn('Deterministic',stop_reason(self.row(result_written=False,returncode=1,error='Traceback\nJobError: unexpected channel-set failure for fixture')))
 def test_retry_limit(self):
  for n in [1,2]:self.assertIsNone(stop_reason(self.row(n,kind='system_error',result_written=False)))
  self.assertIn('3 attempts',stop_reason(self.row(3,kind='system_error',result_written=False)))
 def test_launch_errors_not_false_frozen_stop(self):self.assertIsNone(stop_reason(self.row(3,kind='launcher_error',result_written=False)))
 def test_frozen_stops(self):self.assertIn('mismatch',stop_reason(self.row(kind='frozen_mismatch',error='fixture')))
 def test_actual_frozen_checker(self):
  with tempfile.TemporaryDirectory(dir=BASE) as folder:
   p=pathlib.Path(folder);entries={}
   for i in range(26):
    f=p/str(i);f.write_bytes(b'fixture');entries[f.name]=hashlib.sha256(f.read_bytes()).hexdigest()
   man=p/'FROZEN_v1.10.json';man.write_text(json.dumps({'sha256':entries}))
   with patch.dict(os.environ,{'M15_CODE_ROOT':str(p),'M15_FROZEN_MANIFEST_SHA256':hashlib.sha256(man.read_bytes()).hexdigest()}):
    self.assertEqual(check()['checked'],26);(p/'0').write_bytes(b'bad')
    with self.assertRaises(FrozenMismatch):check()
 def test_no_front_remote_or_aggregate(self):
  app=(BASE/'app.py').read_text();control=(BASE/'control.py').read_text(encoding='utf-8-sig')
  self.assertNotIn('.remote(',control);self.assertNotIn('with app.run',control)
  tree=ast.parse(app);fn=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='analyze');decor=ast.unparse(fn.decorator_list[0]);self.assertIn('block_network=True',decor);self.assertIn('cpu=1',decor);self.assertIn('memory=2048',decor)
  self.assertNotIn("'aggregate'",app);self.assertNotIn("'compare_rounds.py'",control)
if __name__=='__main__':unittest.main()
