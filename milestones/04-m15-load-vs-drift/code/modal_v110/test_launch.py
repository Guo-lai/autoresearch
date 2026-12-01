import unittest,json,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).parent))
from safe_meta import metadata
class MetadataTests(unittest.TestCase):
    def test_skips_scores(self):
        raw=b'{"dataset":"ds003523","subject":"sub-006","session":"ses-01","auc":{"deliberately_invalid":unread},"perm":[invalid],"status":"done","error":"escaped \\\" status and brace }"}'
        got=metadata(raw)
        self.assertEqual(set(got),{'dataset','subject','session','status','error'})
        self.assertEqual(got['status'],'done')
    def test_identity(self):
        self.assertEqual(metadata('{"status":"excluded","drop_run":null,"fingerprint":"abc","R_REPS":20,"N_PERM":100}'),{'status':'excluded','drop_run':None,'fingerprint':'abc','R_REPS':20,'N_PERM':100})
    def test_rejects_truncated(self):
        with self.assertRaises((AssertionError,IndexError)): metadata('{"status":"done","x":[{}]')
if __name__=='__main__': unittest.main()
