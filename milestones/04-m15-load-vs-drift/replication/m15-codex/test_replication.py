"""Independent specification tests. No dataset EEG is used."""
import copy
import csv
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import numpy as np
import rep_session as s
import rep_aggregate as a


def fixture():
    trials = []
    for i in range(60):
        trials.append(dict(id=f"run-1:trial-{i+1}", run=1, identity=i+1,
                           run_index=i, onset=float(i*3), condition=i%3 if i%3<2 else -1,
                           bad=False, usable=i%3<2, index=i))
    x = np.random.default_rng(42).normal(size=(60, 9))
    return trials, x


class SessionTests(unittest.TestCase):

    def test_numpy_json_roundtrip_lossless(self):
        import json
        import struct
        values = dict(flag=np.bool_(True), false_flag=np.bool_(False),
                      integer=np.int64(2**63-1), unsigned=np.uint64(2**64-1),
                      floating=np.float64(np.nextafter(1.0, 2.0)),
                      negative_zero=np.float64(-0.0),
                      array=np.array([[0.0, -0.0], [np.nextafter(1.0, 2.0), np.finfo(np.float64).tiny]]),
                      ints=np.array([-(2**63), 2**63-1], dtype=np.int64),
                      bools=np.array([True, False], dtype=np.bool_),
                      nested=[dict(value=np.float32(0.1))])
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"roundtrip.json"
            s.write_json(path,values)
            decoded=json.loads(path.read_text())
            self.assertFalse(path.with_name(path.name+".partial").exists())
            def exact(original, result):
                if isinstance(original, np.ndarray):
                    self.assertIs(type(result),list)
                    exact(original.tolist(),result)
                elif isinstance(original,dict):
                    self.assertEqual(set(original),set(result))
                    for key in original: exact(original[key],result[key])
                elif isinstance(original,list):
                    self.assertIs(type(result),list)
                    self.assertEqual(len(original),len(result))
                    for left,right in zip(original,result): exact(left,right)
                elif isinstance(original,(bool,np.bool_)):
                    self.assertIs(type(result),bool); self.assertEqual(bool(original),result)
                elif isinstance(original,(int,np.integer)):
                    self.assertIs(type(result),int); self.assertEqual(int(original),result)
                elif isinstance(original,(float,np.floating)):
                    self.assertIs(type(result),float)
                    self.assertEqual(struct.pack(">d",float(original)),struct.pack(">d",result))
                else: self.fail("unexpected fixture type")
            exact(values,decoded)
            with self.assertRaises(ValueError):
                s.write_json(Path(d)/"nan.json",dict(value=np.float64(np.nan)))
            with self.assertRaises(TypeError):
                s.write_json(Path(d)/"unknown.json",dict(value=object()))

    def test_complete_synthetic_json_write(self):
        import json
        trials,x=fixture()
        # Match the scalar type returned by real window-bound checks.
        for trial in trials: trial["in_bounds"]=np.bool_(True)
        obj=s.analyze(trials,x,"ds004117","sub-001","ses-01")
        obj.update(synthetic=True,provenance=s.provenance())
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"session.json"
            s.write_json(path,obj)
            decoded=json.loads(path.read_text())
            a.validate_session(decoded)
            self.assertTrue(decoded["synthetic"])
            self.assertTrue(all(type(t["in_bounds"]) is bool for t in decoded["trials"]))

    def test_seed(self):
        import hashlib
        self.assertEqual(s.seed("ds003523", "sub-018", "ses-01", "0"),
                         int(hashlib.sha256(b"ds003523|sub-018|ses-01|0").hexdigest()[:8],16))

    def test_k_and_baba(self):
        t,x=fixture(); z=s.structure(t)
        self.assertTrue(z["eligible"]); self.assertEqual(z["k"],4)
        for r in (0,9,10,19):
            for c in s.CONSTRUCTIONS:
                ids,y,seg=s.select(t,z["k"],("ds004117","sub-001","ses-01"),r,c)
                self.assertEqual(len(ids),16); self.assertEqual(list(ids),sorted(ids))
                for i in range(4):
                    rows=ids[seg==i]
                    self.assertEqual(len(rows),4)
                    if c=="B": self.assertTrue(all(t[j]["condition"]==((i+r//10)%2) for j in rows))
                    else: self.assertEqual(sum(t[j]["condition"]==0 for j in rows),2)
                    if c=="T": self.assertTrue(np.all(y[seg==i]==((i+r//10)%2)))
                self.assertEqual(s.select(t,4,("ds004117","sub-001","ses-01"),r,c)[0].tolist(),ids.tolist())

    def test_placeholders_and_no_usable(self):
        t,_=fixture(); t[0]["usable"]=False
        self.assertEqual(s.structure(t)["segments"][0],0)
        self.assertEqual(len(s.structure(t)["segments"]),60)
        for q in t: q["usable"]=False
        z=s.structure(t); self.assertFalse(z["eligible"]);self.assertEqual(z["k"],0)

    def test_cv_k4_and_train_scaler(self):
        t,x=fixture(); ids,y,seg=s.select(t,4,("ds004117","sub-001","ses-01"),0,"C")
        for cv in s.CVS:
            v,folds=s.score(x[ids],y,seg,cv,17)
            self.assertTrue(np.isfinite(v));self.assertEqual(len(folds),4 if cv=="shuffled" else 2)
            for f in folds:
                tr=f["train"];te=f["test"]
                self.assertFalse(set(tr)&set(te))
                self.assertTrue(np.allclose(f["scaler_mean"],x[ids][tr].mean(axis=0)))
                self.assertFalse(np.allclose(f["scaler_mean"],x[ids].mean(axis=0)))

    def test_constant_predictions_fail(self):
        t,x=fixture();ids,y,seg=s.select(t,4,("ds004117","sub-001","ses-01"),0,"C")
        with self.assertRaises(s.IntegrityError): s.score(np.zeros_like(x[ids]),y,seg,"shuffled",17)

    def test_convergence_warning_is_error(self):
        import warnings
        t,x=fixture();ids,y,seg=s.select(t,4,("ds004117","sub-001","ses-01"),0,"C")
        def warn(*args,**kwargs):warnings.warn("synthetic nonconvergence",s.ConvergenceWarning)
        with patch.object(s.LogisticRegression,"fit",side_effect=warn):
            with self.assertRaises(s.ConvergenceWarning):s.score(x[ids],y,seg,"shuffled",17)

    def test_loader_with_synthetic_raw(self):
        import mne
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)/"sub-001/ses-01/eeg";folder.mkdir(parents=True)
            base=folder/"sub-001_ses-01_task-WM_run-1_"
            Path(str(base)+"events.tsv").write_text("onset\tevent_type\ttask_role\ttrial\tmemory_cond\n0\tshow_dash\tx\t1\t3\n1\tshow_dash\tbad_trial\t2\t7\n9\tshow_dash\tx\t3\t7\n")
            Path(str(base)+"channels.tsv").write_text("name\ttype\nA\tEEG\nB\tEEG\nC\tEEG\n")
            Path(str(base)+"eeg.set").touch()  # Empty synthetic sentinel; reader is replaced, never opened.
            rng=np.random.default_rng(3)
            raw=mne.io.RawArray(rng.normal(size=(3,2500))*1e-6,mne.create_info(["A","B","C"],500.059,"eeg"),verbose="ERROR")
            with patch.object(mne.io,"read_raw_eeglab",return_value=raw) as reader:
                trials,x,meta=s.load_session(d,"ds004117","sub-001","ses-01")
            reader.assert_called_once()
            self.assertEqual(x.shape,(3,9));self.assertTrue(np.isfinite(x).all())
            self.assertEqual([q["usable"] for q in trials],[True,False,False])
            self.assertFalse(trials[2]["in_bounds"]);self.assertTrue(np.all(x[1:]==0))
            self.assertEqual(meta[0]["original_sfreq"],500.059)

    def test_welch_and_window(self):
        ts=np.arange(375)/250
        xx=np.stack([np.sin(2*np.pi*6*ts),np.sin(2*np.pi*10*ts)])
        f=s.features(xx)
        self.assertEqual(f.shape,(6,)); self.assertGreater(f[0],f[1]); self.assertGreater(f[4],f[3])
        self.assertEqual(s.window_bounds(0,500),(125,500,True))
        self.assertEqual(s.window_bounds(0,499),(125,500,False))
        self.assertEqual(s.window_bounds(-1,500),(-125,250,False))

    def test_parse_and_independent_reread(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sub-001_ses-01_task-WM_run-3_events.tsv"
            p.write_text("onset\tevent_type\ttask_role\ttrial\tmemory_cond\n0\tstart\tx\t0\t3\n1\tx\tx\t1\t3\n2\tshow_dash\tx\t1\t3\n3\tshow_dash\tbad_trial\t1\t3\n4\tx\tx\t2\t7\n")
            q=s.parse_events(p,"ds004117",3)
            self.assertEqual(len(q),2);self.assertEqual(q[0]["onset"],3)
            self.assertTrue(q[0]["bad"]);self.assertTrue(q[1]["bad"])
            for i,t in enumerate(q): t.update(index=i,usable=True)
            s.reread(q,{3:p},"ds004117",("ds004117","sub-001","ses-01"))
            q[0]["condition"]=1
            with self.assertRaises(s.IntegrityError): s.reread(q,{3:p},"ds004117",("ds004117","sub-001","ses-01"))
            p.write_text("onset\ttrial_type\tvalue\n1\tStim Onset: A\tS  1\n2\tx\tS  3\n3\tStim Onset: B\tS  3\n")
            q=s.parse_events(p,"ds003523",1)
            self.assertEqual([t["condition"] for t in q],[0,1])
            p.write_text(p.read_text().replace("S  3","S 3"))
            with self.assertRaises(s.IntegrityError):s.parse_events(p,"ds003523",1)

    def test_complete_synthetic_and_corruption(self):
        t,x=fixture(); obj=s.analyze(t,x,"ds004117","sub-001","ses-01")
        a.validate_session(obj)
        self.assertEqual(len(obj["repetitions"]),20)
        for key in ("repetitions","permutations"):
            bad=copy.deepcopy(obj)
            if key=="repetitions":bad[key].pop()
            else:bad[key]["B"]["shuffled"].pop()
            with self.assertRaises(a.IntegrityError):a.validate_session(bad)
        bad=copy.deepcopy(obj);bad["repetitions"][0]["B"]["cv"]["shuffled"]["auc"]=float("nan")
        with self.assertRaises(a.IntegrityError):a.validate_session(bad)
        mutations = [
            lambda z:z["checks"].update(converged=False),
            lambda z:z["checks"].update(nonconstant=False),
            lambda z:z["structure"].update(k=6),
            lambda z:z["trials"][0].update(usable=False),
            lambda z:z["repetitions"][10]["B"]["labels"].__setitem__(0,1-z["repetitions"][10]["B"]["labels"][0]),
            lambda z:z["repetitions"][0]["B"]["trial_ids"].__setitem__(0,"wrong"),
            lambda z:z["repetitions"][0]["B"]["cv"]["shuffled"]["fold_assignment"].__setitem__(0,99),
            lambda z:z["repetitions"][0]["B"]["cv"]["shuffled"]["folds"][0]["train"].append(0),
            lambda z:z["permutations"]["T"]["blockpair"][0]["labels"].__setitem__(0,9),
        ]
        for mutation in mutations:
            bad=copy.deepcopy(obj);mutation(bad)
            with self.assertRaises(a.IntegrityError):a.validate_session(bad)

    def test_metadata_channels_and_onset_errors(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"channels.tsv"
            p.write_text("name\ttype\nA\teeg\nB\tEOG\nC\tEEG\n")
            self.assertEqual(s.channel_names(p,"ds004117"),["A","C"])
            p.write_text("name\ttype\nA\tEEG\nA\tEEG\n")
            with self.assertRaises(s.IntegrityError):s.channel_names(p,"ds004117")
            p.write_text("onset\ttrial_type\tvalue\n3\tStim Onset\tS  1\n2\tStim Onset\tS  3\n")
            with self.assertRaises(s.IntegrityError):s.parse_events(p,"ds003523",1)

    def test_balancing_diagnostics(self):
        t,x=fixture();t[30:]=[dict(q,run=3,run_index=i) for i,q in enumerate(t[30:])]
        ids,y,seg=s.select(t,4,("ds004117","sub-001","ses-01"),0,"C")
        diag=s.balance(t,ids,s.structure(t)["segments"])
        self.assertAlmostEqual(sum(diag["previous"].values()),1)
        self.assertEqual(set(diag["run_proportion"]),{"1","3"})
        self.assertAlmostEqual(sum(diag["run_proportion"].values()),1)


if __name__=="__main__": unittest.main(verbosity=2)
