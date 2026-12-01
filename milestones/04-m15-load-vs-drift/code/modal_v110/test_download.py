"""Synthetic launch-layer validation. Never downloads dataset data locally."""
import ast,csv,hashlib,json,os,pathlib,sys,tempfile,types,unittest
from unittest.mock import patch
BASE=pathlib.Path(__file__).parent
tree=ast.parse((BASE/'app.py').read_text()); fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='download'); fn.decorator_list=[]
class Volume:
    def __init__(self): self.commits=0
    def reload(self): pass
    def commit(self): self.commits+=1
class Response:
    def __init__(self,value=None,body=None): self.value=value; self.body=body
    def json(self): return self.value
    def raise_for_status(self): pass
    def __enter__(self): return self
    def __exit__(self,*a): pass
    def iter_content(self,size): yield self.body
class Tests(unittest.TestCase):
    def execute(self,fail_times):
        with tempfile.TemporaryDirectory(dir=BASE,prefix='synthetic-download-') as folder:
            p=pathlib.Path(folder); code=p/'code'; admission=code/'admission'; admission.mkdir(parents=True)
            bodies={}; rows=[]; remote=[]; counts={}
            for i in range(24):
                ext=['.set','.fdt','.json','.tsv'][i%4]; name=f'ses-{i//8+1:02}/eeg/synthetic-{i}{ext}'; path='sub-test/'+name
                body=f'synthetic fixture {i}\n'.encode(); bodies[path]=body
                key='MD5E-s'+str(len(body))+'--'+hashlib.md5(body).hexdigest()+ext if ext in ('.set','.fdt') else hashlib.sha1(('blob '+str(len(body))+'\0').encode()+body).hexdigest()
                rows.append({'path':path,'size':len(body),'id':key}); remote.append({'filename':name,'size':len(body),'id':key,'directory':False,'urls':[path]})
            with (admission/'ds003523-1.1.0-confirm-files.tsv').open('w',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=['path','size','id'],delimiter='\t'); writer.writeheader(); writer.writerows(rows)
            class Session:
                def post(self,url,json,timeout):
                    val=remote if 'tree:' in json['query'] else [{'filename':'sub-test','id':'tree','directory':True}]
                    return Response({'data':{'snapshot':{'files':val}}})
                def get(self,url,stream,timeout):
                    url=url.split('/ds003523/',1)[-1]
                    counts[url]=counts.get(url,0)+1
                    body=bodies[url]
                    # Same length corruption proves MD5/blob checks, not just size checks.
                    if counts[url]<=fail_times: body=b'X'+body[1:]
                    return Response(body=body)
            mod=types.ModuleType('requests'); mod.Session=Session
            volume=Volume(); scope={'os':os,'volume':volume}; exec(compile(ast.Module(body=[fn],type_ignores=[]),'download_under_test','exec'),scope)
            (p/'vol').mkdir()
            with patch.dict(sys.modules,{'requests':mod}),patch.dict(os.environ,{'M15_VOLUME_ROOT':str(p/'vol'),'M15_CODE_ROOT':str(code),'M15_LAUNCH_ROOT':str(BASE)}),patch('check_frozen.check',return_value={'checked':26}): result=scope['download']('sub-test')
            self.assertEqual(volume.commits,1)
            self.assertEqual(len((p/'vol/manifests/sub-test.sha256').read_text().splitlines()),24 if fail_times<2 else 0)
            self.assertEqual(set(counts.values()),{1 if fail_times==0 else 2})
            return result
    def test_success_all_24(self): self.assertEqual(self.execute(0)['status'],'ready')
    def test_corruption_retried_once(self): self.assertEqual(self.execute(1)['status'],'ready')
    def test_persistent_corruption_data_error(self):
        out=self.execute(2); self.assertEqual(out['status'],'data_error'); self.assertEqual(len(out['errors']),24)
if __name__=='__main__': unittest.main()
