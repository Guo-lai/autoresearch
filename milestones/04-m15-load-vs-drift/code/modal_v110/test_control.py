import ast,pathlib,unittest,tempfile,json,types,time
BASE=pathlib.Path(__file__).parent
TREE=ast.parse((BASE/'control.py').read_text(encoding='utf-8-sig'))
def function(name,env):
 node=next(x for x in TREE.body if isinstance(x,ast.FunctionDef) and x.name==name);exec(compile(ast.Module(body=[node],type_ignores=[]),'control-under-test','exec'),env);return env[name]
class Tests(unittest.TestCase):
 def test_schedule_never_retries_any_final_result(self):
  for status in ['done','excluded','failed','unreadable']:
   calls=[{'kind':'download','sub':'s','finished':True,'outcome':{'status':'ready'}},{'kind':'analyze','sub':'s','ses':'e','finished':True,'outcome':{'result_written':True,'metadata':{'status':status}}}];submitted=[]
   env={'state':{'calls':calls},'subjects':['s'],'sessions':['e'],'spawn':lambda *a:submitted.append(a)};function('schedule',env)();self.assertEqual(submitted,[])
 def test_schedule_does_not_duplicate_live_calls(self):
  submitted=[];env={'state':{'calls':[{'kind':'download','sub':'s','finished':False}]},'subjects':['s'],'sessions':['e'],'spawn':lambda *a:submitted.append(a)};function('schedule',env)();self.assertEqual(submitted,[])
 def test_poll_spacing_guard(self):
  from policy import stop_reason
  now=time.time();env={'time':time,'state':{'last_poll_round_epoch':now-599,'calls':[{'finished':False,'submitted_epoch':now-1000}]},'save':lambda:self.fail('poll queried too early')};function('poll',env)()
 def test_waits_full_new_batch_to_avoid_extra_round(self):
  now=time.time();env={'time':time,'state':{'calls':[{'finished':False,'submitted_epoch':now-601},{'finished':False,'submitted_epoch':now-599}]},'save':lambda:self.fail('batch was not fully aged')};function('poll',env)()
 def test_one_spawn_one_save_before_next(self):
  state={'calls':[]};saved=[]
  class Function:
   @staticmethod
   def from_name(*a):return Function()
   def spawn(self,*a):
    if state['calls']:self_test.assertEqual(saved[-1],len(state['calls']))
    return types.SimpleNamespace(object_id='fc-fixture-'+str(len(state['calls'])))
  self_test=self;env={'state':state,'modal':types.SimpleNamespace(Function=Function),'APP':'fixture','utc':lambda:'fixture','time':time,'save':lambda:saved.append(len(state['calls']))};f=function('spawn',env);f('download','s1');f('download','s2');self.assertEqual(saved,[1,2])
if __name__=='__main__':unittest.main()
