"""M15 independent implementation from PREREGISTRATION.md v1.9 only."""
import os
for _key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"
import argparse
import csv
import hashlib
import json
import re
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from scipy.signal import welch
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler

CONSTRUCTIONS = ("B", "C", "T")
CVS = ("shuffled", "blockpair")
PREREG_HASH = "098e163e7a244d5165eaf43a99497ad09e48b9454e7ca889fa203c6907dbe53e"
LIST_HASH = "6d631faccf069a627f9df658da8b00ccd1ae9b1db4831d5ec9824994dedee928"


class IntegrityError(RuntimeError):
    pass


def require(ok, message):
    if not ok:
        raise IntegrityError(message)


def seed(*parts):
    return int(hashlib.sha256("|".join(map(str, parts)).encode("utf-8")).hexdigest()[:8], 16)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Same-directory atomic output; transient file is user-specified output, not global tmp.
    tmp = path.with_name(path.name + ".partial")
    def numpy_default(value):
        if isinstance(value, np.bool_):
            return bool(value)
        if isinstance(value, np.integer):
            return int(value)
        if isinstance(value, np.floating):
            native = float(value)
            if np.isfinite(value) and value != native:
                raise TypeError("NumPy floating value cannot be represented losslessly as Python float")
            return native
        if isinstance(value, np.ndarray):
            return value.tolist()
        raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")

    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False,
                              default=numpy_default)+"\n", encoding="utf-8")
    tmp.replace(path)


def rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def parse_events(path, dataset, run):
    table = rows(path)
    result = []
    if dataset == "ds003523":
        for row in table:
            if not row["trial_type"].startswith("Stim Onset"):
                continue
            require(row["value"] in ("S  1", "S  2", "S  3"), "unrecognized ds003523 value")
            result.append(dict(identity=len(result)+1, onset=float(row["onset"]),
                               condition={"S  1":0,"S  3":1,"S  2":-1}[row["value"]], bad=False))
    elif dataset == "ds004117":
        groups = {}
        for row in table:
            if row["trial"] in ("0", "n/a", ""):
                continue
            number = int(row["trial"])
            groups.setdefault(number, []).append(row)
        for number, group in sorted(groups.items()):
            dash = [row for row in group if row["event_type"] == "show_dash"]
            result.append(dict(identity=number, onset=float((dash[-1] if dash else group[0])["onset"]),
                               condition={"3":0,"7":1}.get(group[0]["memory_cond"],-1),
                               bad=not dash or any(row["task_role"]=="bad_trial" for row in group)))
    else:
        raise IntegrityError("unknown dataset")
    require(all(np.isfinite(t["onset"]) for t in result), "nonfinite onset")
    require(all(a["onset"]<=b["onset"] for a,b in zip(result,result[1:])), "onset decreased")
    for i, t in enumerate(result):
        t.update(run=run, run_index=i, id=f"run-{run}:trial-{t['identity']}")
    return result


def discover(root, dataset, subject, session, drop_run=None):
    require(dataset in ("ds003523","ds004117"), "unknown dataset")
    require(bool(re.fullmatch(r"sub-\d{3}",subject)), "full BIDS subject required")
    require(session in ("ses-01","ses-02","ses-03"), "invalid session")
    require(dataset!="ds004117" or session=="ses-01", "ds004117 session must be ses-01")
    folder = Path(root)/subject/session/"eeg"
    files = sorted(folder.glob(f"{subject}_{session}_*events.tsv"))
    require(bool(files), f"no event files: {folder}")
    by_run = {}
    for path in files:
        match = re.search(r"_run-(\d+)_", path.name)
        run = int(match[1]) if dataset=="ds004117" and match else 1
        require(dataset!="ds004117" or match is not None, "missing run in filename")
        require(run not in by_run, "duplicate run")
        by_run[run] = path
    if drop_run is not None:
        require(drop_run in by_run, "requested drop-run absent")
        del by_run[drop_run]
    require(bool(by_run), "no retained runs")
    return dict(sorted(by_run.items()))


def channel_names(path, dataset):
    table = rows(path)
    names = [r["name"] for r in table]
    require(len(names)==len(set(names)), "duplicate channel names")
    if dataset=="ds003523":
        require(names.count("VEOG")==names.count("EKG")==1, "VEOG/EKG count")
        names = [n for n in names if n not in ("VEOG","EKG")]
        require(len(names)==63, "expected 63 scalp channels")
    else:
        names = [r["name"] for r in table if r["type"].upper()=="EEG"]
        require(bool(names), "no EEG channels")
    return names


def window_bounds(onset, n_times):
    s0 = int(np.round(onset*250))
    lo, hi = s0+125, s0+500
    return lo, hi, lo>=0 and hi<=n_times


def preprocess(raw, names):
    raw.pick(names)
    require(raw.ch_names==names, "picked channel order mismatch")
    raw.filter(1,40,method="fir",fir_design="firwin",l_trans_bandwidth=1.0,
               h_trans_bandwidth=10.0,phase="zero",verbose="ERROR")
    raw.set_eeg_reference("average",projection=False,verbose="ERROR")
    raw.resample(250,verbose="ERROR")
    return raw


def features(epoch):
    require(epoch.ndim==2 and epoch.shape[1]==375, "epoch must be channels x 375")
    freq, power = welch(epoch,fs=250,nperseg=250,noverlap=125,window="hann",detrend="constant",axis=-1)
    out = np.stack([np.log10(power[:,(freq>=a)&(freq<=b)].mean(axis=-1)+1e-20)
                    for a,b in ((4,7),(8,12),(13,30))],axis=1).ravel(order="C")
    require(np.isfinite(out).all(), "nonfinite features")
    return out


def load_session(root, dataset, subject, session, drop_run=None):
    import mne
    paths = discover(root,dataset,subject,session,drop_run)
    trials, vectors, metadata = [], [], []
    width = None
    for run, event_path in paths.items():
        stem = str(event_path)[:-len("events.tsv")]
        names = channel_names(stem+"channels.tsv",dataset)
        if width is None: width = len(names)*3
        require(width==len(names)*3, "run feature width mismatch")
        local = parse_events(event_path,dataset,run)
        eeg_path = Path(stem+"eeg.set")
        if not eeg_path.is_file(): raise FileNotFoundError(eeg_path)
        raw = mne.io.read_raw_eeglab(eeg_path,preload=True,verbose="ERROR")
        original_rate = float(raw.info["sfreq"])
        raw = preprocess(raw,names)
        for t in local:
            lo,hi,in_bounds = window_bounds(t["onset"],raw.n_times)
            t.update(index=len(trials),in_bounds=in_bounds,
                     usable=t["condition"] in (0,1) and not t["bad"] and in_bounds)
            vectors.append(features(raw.get_data(start=lo,stop=hi)) if t["usable"] else np.zeros(width))
            trials.append(t)
        metadata.append(dict(run=run,events=str(event_path),events_sha256=sha(event_path),
                             channels=str(stem+"channels.tsv"),channels_sha256=sha(stem+"channels.tsv"),
                             eeg=str(eeg_path),original_sfreq=original_rate,n_times=raw.n_times,channels_selected=names))
        raw.close()
        del raw
    x = np.asarray(vectors,dtype=float).reshape(len(trials),width)
    reread(trials,paths,dataset,(dataset,subject,session))
    return trials,x,metadata


def reread(trials, paths, dataset, key):
    usable = [t for t in trials if t["usable"]]
    chosen = np.random.default_rng(seed(*key,"reread")).choice(len(usable),size=min(3,len(usable)),replace=False)
    for ix in chosen:
        t = usable[ix]; table = rows(paths[t["run"]])
        # Intentionally independent reconstruction; does not call parse_events.
        if dataset=="ds003523":
            anchors = [row for row in table if row["trial_type"].startswith("Stim Onset")]
            row = anchors[t["identity"]-1]
            expected = (float(row["onset"]),{"S  1":0,"S  3":1,"S  2":-1}[row["value"]],False,t["identity"]-1)
        else:
            numbers = sorted({int(row["trial"]) for row in table if row["trial"] not in ("0","n/a","")})
            group = [row for row in table if row["trial"] not in ("0","n/a","") and int(row["trial"])==t["identity"]]
            dash_indices = [i for i,row in enumerate(group) if row["event_type"]=="show_dash"]
            row = group[dash_indices[-1]] if dash_indices else group[0]
            expected = (float(row["onset"]),{"3":0,"7":1}.get(group[0]["memory_cond"],-1),
                        len(dash_indices)==0 or any(row["task_role"]=="bad_trial" for row in group),numbers.index(t["identity"]))
        require(expected==(t["onset"],t["condition"],t["bad"],t["run_index"]), "event independent reread mismatch")


def structure(trials):
    segments = np.empty(len(trials),dtype=int)
    counts = []
    for i, indices in enumerate(np.array_split(np.arange(len(trials)),4)):
        segments[indices] = i
        counts.append([sum(trials[j]["usable"] and trials[j]["condition"]==c for j in indices) for c in (0,1)])
    counts = np.array(counts,dtype=int)
    k = int(2*(counts.min()//2))
    totals = counts.sum(axis=0)
    return dict(k=k,eligible=bool(k>=4 and np.all(totals>=20)),counts=counts.tolist(),
                totals=totals.tolist(),segments=segments.tolist(),n_trials=len(trials),
                out_of_bounds=sum(not t.get("in_bounds",True) for t in trials))


def select(trials,k,key,r,construction):
    z = structure(trials)
    require(z["eligible"] and k==z["k"], "sampling requires admitted structure")
    seg = np.asarray(z["segments"])
    selected = []
    for i in range(4):
        label = (i+r//10)%2
        for c,name in ((0,"L"),(1,"H")):
            if construction=="B" and c!=label: continue
            candidates = np.array([j for j,t in enumerate(trials) if seg[j]==i and t["usable"] and t["condition"]==c],dtype=int)
            rng = np.random.default_rng(seed(*key,str(r),construction,str(i),name))
            selected.extend(rng.choice(candidates,size=k if construction=="B" else k//2,replace=False).tolist())
    ids = np.array(sorted(selected),dtype=int)
    y = np.array([(int(seg[j])+r//10)%2 if construction=="T" else trials[j]["condition"] for j in ids],dtype=int)
    require(len(set(ids))==4*k and np.array_equal(np.bincount(y,minlength=2),[2*k,2*k]), "construction balance")
    return ids,y,seg[ids]


def score(x,y,segments,cv,random_state):
    require(np.isfinite(x).all(), "nonfinite classifier input")
    if cv=="shuffled":
        splits = StratifiedKFold(4,shuffle=True,random_state=random_state).split(x,y)
    elif cv=="blockpair":
        splits = [(np.flatnonzero(segments>=2),np.flatnonzero(segments<2)),
                  (np.flatnonzero(segments<2),np.flatnonzero(segments>=2))]
    else: raise IntegrityError("unknown CV")
    folds = []
    for train,test in splits:
        require(not set(train)&set(test), "train/test overlap")
        require(len(set(train)|set(test))==len(y), "fold coverage")
        require(np.bincount(y[train],minlength=2).min()>=(6 if cv=="shuffled" else 4), "train class count")
        require(np.bincount(y[test],minlength=2).min()>=(2 if cv=="shuffled" else 4), "test class count")
        scaler = StandardScaler().fit(x[train])
        require(scaler.n_samples_seen_==len(train), "scaler sample count")
        model = LogisticRegression(C=1.0,solver="lbfgs",max_iter=1000,tol=1e-4,fit_intercept=True)
        with warnings.catch_warnings():
            warnings.simplefilter("error",ConvergenceWarning)
            model.fit(scaler.transform(x[train]),y[train])
        decision = model.decision_function(scaler.transform(x[test]))
        require(np.isfinite(decision).all(), "nonfinite decisions")
        require(not np.all(decision==decision[0]), "all-equal decisions: legitimate constant predictions still fail prereg section 7")
        auc = float(roc_auc_score(y[test],decision))
        require(np.isfinite(auc), "nonfinite AUC")
        folds.append(dict(train=train.tolist(),test=test.tolist(),auc=auc,
                          scaler_mean=scaler.mean_.tolist(),n_iter=model.n_iter_.tolist()))
    return float(np.mean([f["auc"] for f in folds])),folds


def balance(trials,ids,segments):
    runs = sorted({t["run"] for t in trials})
    segment_rows = [np.flatnonzero(np.asarray(segments)==i) for i in range(4)]
    previous = {"L":0,"H":0,"other":0,"none":0}
    distance = []
    for j in ids:
        t = trials[j]
        if t["run_index"]==0: previous["none"]+=1
        else: previous[{0:"L",1:"H"}.get(trials[j-1]["condition"],"other")]+=1
        nrun = sum(q["run"]==t["run"] for q in trials)
        distance.append(min(t["run_index"],nrun-1-t["run_index"]))
    return dict(segment_relative_position=[float(np.mean([(j-ss[0])/(len(ss)-1) for j in ids if segments[j]==i]))
                                            for i,ss in enumerate(segment_rows)],
                previous={k:v/len(ids) for k,v in previous.items()},
                run_proportion={str(run):sum(trials[j]["run"]==run for j in ids)/len(ids) for run in runs},
                run_boundary_distance=float(np.mean(distance)),original_index_mean=float(np.mean(ids)))


def analyze(trials,x,dataset,subject,session,drop_run=None):
    require(len(trials)==len(x), "feature/trial alignment")
    require([t["index"] for t in trials]==list(range(len(trials))), "sequence index")
    require(len({t["id"] for t in trials})==len(trials), "duplicate trial IDs")
    z = structure(trials)
    obj = dict(schema="m15-independent-v1",dataset=dataset,subject=subject,session=session,
               drop_run=drop_run,status="complete" if z["eligible"] else "structural_exclusion",
               structure=z,trials=trials,checks=dict(converged=True,finite=True,nonconstant=True,reread=True))
    if not z["eligible"]: return obj
    key = (dataset,subject,session)
    repetitions = []
    for r in range(20):
        repeat = {}
        for c in CONSTRUCTIONS:
            ids,y,seg = select(trials,z["k"],key,r,c)
            record = dict(indices=ids.tolist(),trial_ids=[trials[i]["id"] for i in ids],labels=y.tolist(),
                          segments=seg.tolist(),balance=balance(trials,ids,z["segments"]),cv={})
            for cv in CVS:
                auc,folds = score(x[ids],y,seg,cv,seed(*key,str(r),c,"cv")%2**31)
                assignment = np.full(len(ids),-1,dtype=int)
                for f,fold in enumerate(folds):
                    assignment[fold["test"]]=f
                    fold["train_ids"]=[trials[ids[i]]["id"] for i in fold["train"]]
                    fold["test_ids"]=[trials[ids[i]]["id"] for i in fold["test"]]
                record["cv"][cv] = dict(auc=auc,fold_assignment=assignment.tolist(),folds=folds)
            repeat[c]=record
        repetitions.append(repeat)
    obj["repetitions"]=repetitions
    obj["aucs"]={c:{cv:float(np.mean([r[c]["cv"][cv]["auc"] for r in repetitions])) for cv in CVS} for c in CONSTRUCTIONS}
    obj["delta"]={cv:obj["aucs"]["B"][cv]-obj["aucs"]["C"][cv] for cv in CVS}
    obj["D"]=obj["delta"]["shuffled"]-obj["delta"]["blockpair"]
    permutations={}
    for c in CONSTRUCTIONS:
        base=repetitions[0][c]; ids=np.asarray(base["indices"]); seg=np.asarray(base["segments"])
        permutations[c]={}
        for cv in CVS:
            values=[]
            for j in range(20):
                rng=np.random.default_rng(seed(*key,c,cv,"perm",str(j)))
                y=np.array(base["labels"],dtype=int)
                if cv=="shuffled": y=rng.permutation(y)
                else:
                    for half in (seg<2,seg>=2): y[half]=rng.permutation(y[half])
                auc,folds=score(x[ids],y,seg,cv,seed(*key,c,cv,"permcv",str(j))%2**31)
                values.append(dict(auc=auc,labels=y.tolist(),folds=folds))
            permutations[c][cv]=values
    obj["permutations"]=permutations
    obj["permutation_mean"]={c:{cv:float(np.mean([v["auc"] for v in permutations[c][cv]])) for cv in CVS} for c in CONSTRUCTIONS}
    return obj


def provenance():
    import scipy, sklearn, mne
    return dict(prereg_sha256=PREREG_HASH,subject_lists_sha256=LIST_HASH,implementation_sha256=sha(__file__),
                python=sys.version,numpy=np.__version__,scipy=scipy.__version__,sklearn=sklearn.__version__,mne=mne.__version__,
                utc=datetime.now(timezone.utc).isoformat(),threads={k:os.environ[k] for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS")})


def selftest(output=None):
    import unittest
    from test_replication import SessionTests
    result=unittest.TextTestRunner(verbosity=2,stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromTestCase(SessionTests))
    require(result.wasSuccessful(), "synthetic session tests failed")
    import mne
    t=np.arange(4000)/500.059
    data=np.stack([np.sin(2*np.pi*f*t)+.01*np.cos(2*np.pi*19*t) for f in (6,10,20)])*1e-6
    raw=mne.io.RawArray(data,mne.create_info(["a","b","c"],500.059,"eeg"),verbose="ERROR")
    raw=preprocess(raw,["a","b","c"])
    require(raw.info["sfreq"]==250 and np.isfinite(features(raw.get_data(start=125,stop=500))).all(), "synthetic RawArray pipeline")
    raw.close()
    print("PASS: synthetic RawArray filter/reference/resample/window/Welch; no dataset EEG opened")
    if output is not None:
        from test_replication import fixture
        trials,x=fixture()
        obj=analyze(trials,x,"ds004117","sub-001","ses-01")
        obj.update(synthetic=True,provenance=provenance())
        write_json(output,obj)
        print("Written synthetic-only result JSON")
    print("PASS: session synthetic selftest")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset",nargs="?",choices=("ds003523","ds004117"))
    parser.add_argument("subject",nargs="?");parser.add_argument("session",nargs="?")
    parser.add_argument("data_root",nargs="?");parser.add_argument("output",nargs="?")
    parser.add_argument("--drop-run",type=int);parser.add_argument("--selftest",action="store_true")
    parser.add_argument("--selftest-output",type=Path)
    parser.add_argument("--allow-real-eeg",action="store_true",help="stage 2 authorization interlock")
    args=parser.parse_args()
    if args.selftest: selftest(args.selftest_output);return
    if not all((args.dataset,args.subject,args.session,args.data_root,args.output)):parser.error("five positional arguments required")
    if not args.allow_real_eeg:parser.error("real EEG disabled; stage 2 requires --allow-real-eeg")
    trials,x,metadata=load_session(args.data_root,args.dataset,args.subject,args.session,args.drop_run)
    obj=analyze(trials,x,args.dataset,args.subject,args.session,args.drop_run)
    obj.update(metadata=metadata,provenance=provenance())
    write_json(args.output,obj)
    if obj["status"]=="structural_exclusion":
        p=Path(args.output).with_suffix(".exclusions.tsv")
        p.write_text("dataset\tsubject\tsession\tk\tusable_L\tusable_H\n"+
                     f"{args.dataset}\t{args.subject}\t{args.session}\t{obj['structure']['k']}\t{obj['structure']['totals'][0]}\t{obj['structure']['totals'][1]}\n",encoding="utf-8")
    print("Written session engineering status:",obj["status"])


if __name__=="__main__":main()
