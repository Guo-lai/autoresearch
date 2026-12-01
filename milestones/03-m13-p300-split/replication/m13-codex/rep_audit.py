#!/usr/bin/env python3
"""Independent M13 analysis from frozen registration; never imports formal code."""
import os
# Before any numeric imports. Do not overwrite HOME or persistent MNE configuration.
for _k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[_k]="1"
os.environ["HF_HUB_OFFLINE"]="1"
os.environ["MNE_DATA"]="<DATA_DIR>/mne_data"
os.environ["MOABB_DOWNLOAD_PROVIDER"]="upstream"
os.environ["MNE_DONTWRITE_HOME"]="true"
os.environ["TMPDIR"]="<RUNS_DIR>/<run-id>/work"
import sys
sys.dont_write_bytecode=True
import argparse
import gc
import hashlib
import importlib.metadata
import json
import re
import resource
import time
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from pyriemann.estimation import XdawnCovariances
from pyriemann.tangentspace import TangentSpace

ROOT=Path("<PROJECT_ROOT>")
OUTROOT=ROOT/"replications/m13-codex"
WORK=Path("<RUNS_DIR>/<run-id>/work")
PREREG=ROOT/"m13-p300-split/PREREGISTRATION.md"
HASH="ed0ed0aec0be3f5bfd1e936ab4806ae442b1ba085ef6096d338595e5771df542"
SPEC={"BNCI2014_008":(120,20),"BNCI2014_009":(96,16),"BI2013a":(96,16),
      "BNCI2015_003":(540,15),"Huebner2017":(68,16),"Lee2019_ERP":(60,10)}
EXPECTED={"mne":"1.13.2","moabb":"1.7.2","scikit-learn":"1.9.1","pyriemann":"0.12"}

def install_io_guard():
    """Fail closed: no sockets, subprocesses, or writes outside authorized roots."""
    def permitted(p):
        if isinstance(p,int): return True
        p=Path(os.fsdecode(p)).resolve()
        return p.is_relative_to(OUTROOT) or p.is_relative_to(WORK)
    def guard(event,args):
        if event in ("socket.connect","socket.connect_ex","socket.getaddrinfo","socket.bind"):
            raise RuntimeError("OFFLINE: network prohibited; missing data is a job error")
        if event in ("subprocess.Popen","os.system"):
            raise RuntimeError("subprocess prohibited inside analysis")
        if event=="open":
            _,mode,flags=args
            write=(mode is not None and any(c in mode for c in "wax+")) or (
                flags is not None and flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            if write and not permitted(args[0]):
                raise PermissionError("write outside authorized roots: "+str(args[0]))
        if event in ("os.mkdir","os.remove","os.rmdir","os.chmod","os.truncate","os.utime"):
            if not permitted(args[0]):
                raise PermissionError("mutation outside authorized roots: "+str(args[0]))
        if event in ("os.rename","os.link","os.symlink"):
            if not all(permitted(p) for p in args[:2]):
                raise PermissionError("move/link outside authorized roots")
    sys.addaudithook(guard)

def run_key(s):
    m=re.search(r"\d+",str(s))
    return (int(m.group()) if m else -1,str(s))

def check_run(times,y,n,target):
    times=np.asarray(times)
    y=np.asarray(y)
    gaps=np.diff(times)
    threshold=max(2.5*float(np.median(gaps)),1.) if len(gaps) else 1.
    boundary=gaps[n-1::n]
    reasons=[]
    if len(y)<n or len(y)%n:
        reasons.append("A: event count is not a positive multiple of N")
    if len(times)!=len(y) or (len(gaps) and np.any(gaps<=0)):
        raise ValueError("event times unordered or count mismatch")
    if len(boundary) and np.any(boundary<=threshold):
        reasons.append("B: non-long boundary")
    if not len(y)%n and len(y)>=n:
        if np.any(y.reshape(-1,n).sum(axis=1)!=target):
            reasons.append("C: wrong integer target count")
    else:
        reasons.append("C: incomplete trial")
    return {"n_epochs":len(y),"threshold_s":threshold,
            "isi_median_s":float(np.median(gaps)) if len(gaps) else None,
            "min_boundary_s":float(boundary.min()) if len(boundary) else None,
            "n_trials":len(y)//n,"reasons":reasons,"status":"excluded" if reasons else "ok"}

def c_splits(groups,seed,k=5):
    trials=np.unique(groups)
    if len(trials)<k: raise ValueError("too few trials")
    rng=np.random.RandomState(seed)
    assigned={}
    for start in range(0,len(trials),k):
        block=trials[start:start+k]
        folds=rng.permutation(k)[:len(block)]
        assigned.update(zip(block,folds))
    f=np.array([assigned[g] for g in groups])
    return [(np.flatnonzero(f!=i),np.flatnonzero(f==i)) for i in range(k)]

def r_splits(y,seed,k=5):
    return list(StratifiedKFold(k,shuffle=True,random_state=seed).split(np.zeros(len(y)),y))

def purged(train,test,times,runs,win):
    keep=np.ones(len(train),bool)
    for run in np.unique(runs[test]):
        a=np.flatnonzero(runs[train]==run)
        b=np.sort(times[test[runs[test]==run]])
        if not len(a): continue
        v=times[train[a]]
        ix=np.searchsorted(b,v)
        dist=np.minimum(abs(v-b[np.clip(ix,0,len(b)-1)]),
                        abs(v-b[np.clip(ix-1,0,len(b)-1)]))
        keep[a]=dist>=win
    return train[keep]

def arm_splits(y,groups,times,runs,win,seed,extra=False):
    r=r_splits(y,seed)
    rg=[(purged(tr,te,times,runs,win),te) for tr,te in r]
    rng=np.random.RandomState(seed)
    rm=[]
    for (tr,te),(gtr,_) in zip(r,rg):
        parts=[rng.choice(tr[y[tr]==c],int(np.sum(y[gtr]==c)),replace=False) for c in (0,1)]
        rm.append((np.sort(np.concatenate(parts)),te))
    out={"R":r,"C":c_splits(groups,seed),"RG":rg,"Rm":rm}
    if extra: out.update(R3=r_splits(y,seed,3),C3=c_splits(groups,seed,3))
    return out

def enough(y,train):
    return np.sum(y[train]==0)>=10 and np.sum(y[train]==1)>=10

def pipeline(name):
    if name=="P1":
        return make_pipeline(XdawnCovariances(nfilter=4,estimator="lwf",classes=[1]),
                             TangentSpace(),LogisticRegression(C=1.0))
    return make_pipeline(StandardScaler(),LinearDiscriminantAnalysis(solver="lsqr",shrinkage="auto"))

def features(x,sfreq):
    # Deterministic, label-free anti-alias resampling outside folds.
    decim=max(1,int(round(sfreq/32.)))
    return resample_poly(x,up=1,down=decim,axis=-1).reshape(len(x),-1),decim

def evaluate(x,y,groups,splits,pname):
    folds=[]
    cells=[]
    flags=[]
    for fi,(tr,te) in enumerate(splits):
        row={"fold":fi,"n_train":len(tr),"n_test":len(te),
             "n_test_trials":len(np.unique(groups[te])),
             "train_class_counts":[int(np.sum(y[tr]==c)) for c in (0,1)],
             "auc":None}
        if not enough(y,tr):
            row["skip"]="train_class_lt_10"
            folds.append(row)
            continue
        if len(np.unique(y[te]))<2:
            flags.append({"fold":fi,"reason":"single_class_test"})
            folds.append(row); continue
        model=pipeline(pname)
        try:
            model.fit(x[tr],y[tr])
            scores=np.asarray(model.decision_function(x[te])).reshape(-1)
            pred=model.predict(x[te])
            row["single_class_prediction"]=len(np.unique(pred))<2
            if not np.isfinite(scores).all() or np.ptp(scores)==0:
                flags.append({"fold":fi,"reason":"nonfinite_or_constant_score"})
            else:
                row["auc"]=float(roc_auc_score(y[te],scores))
                for g in np.unique(groups[te]):
                    mask=groups[te]==g
                    if len(np.unique(y[te][mask]))==2:
                        cells.append(float(roc_auc_score(y[te][mask],scores[mask])))
        except Exception as e:
            flags.append({"fold":fi,"reason":"fit_error","type":type(e).__name__,"message":str(e)})
        folds.append(row)
    complete=all(f["auc"] is not None for f in folds)
    return {"auc":float(np.mean([f["auc"] for f in folds])) if complete else None,
            "within_auc":float(np.mean(cells)) if complete and cells else None,
            "within_cells_n":len(cells),"mean_n_train":float(np.mean([len(tr) for tr,_ in splits])),
            "mean_n_test_trials":float(np.mean([len(np.unique(groups[te])) for _,te in splits])),
            "folds":folds,"flags":flags}

def avg(vals,require_all=False):
    vals=list(vals)
    if require_all and any(v is None for v in vals): return None
    vals=[v for v in vals if v is not None]
    return float(np.mean(vals)) if vals else None

def diff(a,b):
    return None if a is None or b is None else float(a-b)

def session_analysis(x,y,g,t,r,win,sfreq,extra):
    p2,decim=features(x,sfreq)
    data={"P1":x,"P2":p2}
    seeds={p:{} for p in data}
    flags=[]
    for seed in range(5):
        arms=arm_splits(y,g,t,r,win,seed,extra)
        for p in data:
            seeds[p][str(seed)]={}
            for arm,ss in arms.items():
                val=evaluate(data[p],y,g,ss,p)
                seeds[p][str(seed)][arm]=val
                flags.extend({"pipeline":p,"seed":seed,"arm":arm,**f} for f in val["flags"])
        print("completed real seed="+str(seed),flush=True)
    results={}
    for p,byseed in seeds.items():
        arms=list(byseed["0"])
        # Any insufficient RG fold invalidates both RG/Rm for this session.
        invalid_rg=any(byseed[str(s)]["RG"]["auc"] is None for s in range(5))
        auc={a:avg((byseed[str(s)][a]["auc"] for s in range(5)),True) for a in arms}
        within={a:avg((byseed[str(s)][a]["within_auc"] for s in range(5)),True) for a in arms}
        if invalid_rg:
            for a in ("RG","Rm"): auc[a]=None; within[a]=None
        results[p]={"auc":auc,"within_auc":within,
                    "delta":{"R_minus_C":diff(auc["R"],auc["C"]),
                             "within_R_minus_C":diff(within["R"],within["C"]),
                             "Rm_minus_RG":diff(auc["Rm"],auc["RG"]),
                             "R3_minus_C3":diff(auc.get("R3"),auc.get("C3"))},
                    "mean_n_train":{a:avg(byseed[str(s)][a]["mean_n_train"] for s in range(5)) for a in arms},
                    "mean_n_test_trials":{a:avg(byseed[str(s)][a]["mean_n_test_trials"] for s in range(5)) for a in arms}}
    return {"results":results,"seeds":seeds,"flags":flags,
            "p2_decimation":decim,"p2_hz":sfreq/decim}

def null_analysis(x,y,g,sfreq,rng=None):
    p2,_=features(x,sfreq)
    data={"P1":x,"P2":p2}
    rng=np.random.RandomState(20261108) if rng is None else rng
    results={p:[] for p in data}
    attempts=[]
    flags=[]
    for rep in range(5):
        for attempt in range(1,10001):
            yn=rng.binomial(1,float(y.mean()),len(y))
            if yn.sum()<5 or yn.sum()>len(y)-5: continue
            arms={"R":r_splits(yn,rep),"C":c_splits(g,rep)}
            if all(enough(yn,tr) and len(np.unique(yn[te]))==2
                   for ss in arms.values() for tr,te in ss):
                break
        else: raise RuntimeError("null redraw exhausted 10000 attempts")
        attempts.append(attempt)
        for p in data:
            row={a:evaluate(data[p],yn,g,ss,p) for a,ss in arms.items()}
            results[p].append(row)
            for a,v in row.items():
                flags.extend({"pipeline":p,"repetition":rep,"arm":a,**f} for f in v["flags"])
        print("completed null repetition="+str(rep),flush=True)
    summary={}
    for p,rows in results.items():
        auc={a:avg((v[a]["auc"] for v in rows),True) for a in ("R","C")}
        summary[p]={**auc,"delta":diff(auc["R"],auc["C"])}
    return {"results":summary,"repetitions_detail":results,"redraw_attempts":attempts,"flags":flags}

def loaded_sessions(name,subject):
    # Only dependency source, not original M13 implementation.
    import mne
    from moabb import datasets
    from moabb.paradigms import P300
    mne.set_log_level("ERROR")
    cls=getattr(datasets,name)
    kw={"non_adaptive":True,"adaptive":False,"training":True,"online":False} if name=="BI2013a" else {}
    if name=="Lee2019_ERP": kw={"train_run":True,"test_run":True,"resting_state":False}
    # Lee's two raw files must never be loaded together on the 12 GB machine.
    batches=[{"sessions":[s]} for s in (1,2)] if name=="Lee2019_ERP" else [{}]
    for b in batches:
        ds=cls(**kw,**b)
        if subject not in ds.subject_list: raise ValueError("invalid subject")
        ep,labels,meta=P300().get_data(ds,subjects=[subject],return_epochs=True,
                                     cache_config={"use":False},n_jobs=1)
        sfreq=float(ep.info["sfreq"])
        # Epochs output is volts; MOABB array convention is microvolts.
        for session in sorted(meta.session.unique(),key=run_key):
            ix=np.flatnonzero(np.asarray(meta.session==session))
            e=ep[ix]
            yield str(session),e.get_data(copy=True)*1e6,(np.asarray(labels)[ix]=="Target").astype(int),np.asarray(meta.iloc[ix].run).astype(str),e.events[:,0]/sfreq,sfreq,len(e.times)/sfreq,float(e.tmin),float(e.tmax)
            del e
        del ep,labels,meta
        gc.collect()

def prepare_session(name,x,y,r,t,win):
    n,target=SPEC[name]
    reports=[]
    xs=[]; ys=[]; gs=[]; ts=[]; rs=[]
    offset=0
    for run in sorted(np.unique(r),key=run_key):
        ix=np.flatnonzero(r==run)
        ix=ix[np.argsort(t[ix],kind="stable")]
        report=check_run(t[ix],y[ix],n,target)
        report.update(run=str(run),gap_ge_win=None if report["min_boundary_s"] is None else report["min_boundary_s"]>=win)
        reports.append(report)
        if report["status"]!="ok": continue
        xs.append(x[ix]); ys.append(y[ix]); ts.append(t[ix]-t[ix][0]); rs.append(r[ix])
        gs.append(np.arange(len(ix))//n+offset)
        offset+=len(ix)//n
    if offset<5: return reports,None
    return reports,tuple(np.concatenate(v) for v in (xs,ys,gs,ts,rs))

def execute(name,subject,do_null):
    if hashlib.sha256(PREREG.read_bytes()).hexdigest()!=HASH:
        raise RuntimeError("frozen registration mismatch")
    versions={p:importlib.metadata.version(p) for p in EXPECTED}
    if versions!=EXPECTED: raise RuntimeError("version mismatch: "+str(versions))
    start=time.perf_counter()
    null_seed=20261108+(subject-1)*100003+list(SPEC).index(name)*1009
    null_rng=np.random.RandomState(null_seed)
    out={"schema":"m13-independent-v1","prereg_sha256":HASH,
         "dataset":name,"subject":subject,"cv_seeds":list(range(5)),
         "implementation_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         "mode":"development" if subject==1 else "confirmation",
         "versions":versions,"null_rng_seed":null_seed,"status":"ok","flags":[],"sessions":[],"subject_results":{},"null":None}
    for sid,x,y,r,t,sf,win,tmin,tmax in loaded_sessions(name,subject):
        reports,prepared=prepare_session(name,x,y,r,t,win)
        record={"session":sid,"status":"excluded" if prepared is None else "ok",
                "run_checks":reports,"sfreq":sf,"window_s":win,"tmin":tmin,"tmax":tmax}
        if prepared is not None:
            xx,yy,g,tt,rr=prepared
            del x
            print("session="+sid+" epochs="+str(len(yy))+" trials="+str(len(np.unique(g))),flush=True)
            record["analysis"]=session_analysis(xx,yy,g,tt,rr,win,sf,name=="BNCI2014_009")
            out["flags"].extend({"session":sid,**f} for f in record["analysis"]["flags"])
            if do_null:
                record["null"]=null_analysis(xx,yy,g,sf,null_rng)
                out["flags"].extend({"session":sid,"null":True,**f} for f in record["null"]["flags"])
            del xx,yy,g,tt,rr,prepared
        out["sessions"].append(record)
        gc.collect()
    kept=[s for s in out["sessions"] if s["status"]=="ok"]
    if not kept: out["status"]="excluded"
    for p in ("P1","P2"):
        arms=("R","C","RG","Rm","R3","C3") if name=="BNCI2014_009" else ("R","C","RG","Rm")
        sr=[s["analysis"]["results"][p] for s in kept]
        out["subject_results"][p]={
            "auc":{a:avg((v["auc"][a] for v in sr),a not in ("RG","Rm")) for a in arms},
            "within_auc":{a:avg((v["within_auc"][a] for v in sr),a not in ("RG","Rm")) for a in arms},
            # Paired per-session contrasts, never subtract unmatched session means.
            "delta":{k:avg((v["delta"][k] for v in sr),k=="R_minus_C") for k in
                     ("R_minus_C","within_R_minus_C","Rm_minus_RG","R3_minus_C3")}}
    if do_null:
        out["null"]={"repetitions":list(range(5)),
                     "session_status":{s["session"]:s["status"] for s in out["sessions"]},
                     "flags":[f for f in out["flags"] if f.get("null")],
                     "subject_results":{p:{a:avg((s["null"]["results"][p][a] for s in kept),True)
                                           for a in ("R","C","delta")} for p in ("P1","P2")}}
    out["elapsed_s"]=time.perf_counter()-start
    out["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return out

def selftest():
    # Construct known boundaries. Wrong count/target/gap must exclude whole run.
    n=120; target=20
    t=np.concatenate([np.arange(n)*.25+j*32 for j in range(11)])
    y=np.tile(np.r_[np.ones(target,int),np.zeros(n-target,int)],11)
    g=np.arange(len(y))//n
    assert check_run(t,y,n,target)["status"]=="ok"
    assert check_run(t[:-1],y[:-1],n,target)["status"]=="excluded"
    bad=y.copy(); bad[0]=0
    assert any(s.startswith("C:") for s in check_run(t,bad,n,target)["reasons"])
    assert any(s.startswith("B:") for s in check_run(np.arange(len(y))*.25,y,n,target)["reasons"])
    assert check_run([],[],n,target)["threshold_s"]==1
    for seed in range(5):
        folds=c_splits(g,seed)
        owner={}
        for fi,(tr,te) in enumerate(folds):
            assert not set(g[tr])&set(g[te])
            for v in np.unique(g[te]): owner[v]=fi
        for start in range(0,11,5):
            assert len({owner[v] for v in range(start,min(start+5,11))})==min(5,11-start)
        assert sorted(np.concatenate([te for _,te in folds]).tolist())==list(range(len(y)))
    trains=arm_splits(y,g,t,np.array(["0"]*len(t)),1.004,0)
    for (rtr,rte),(gtr,gte),(mtr,mte) in zip(trains["R"],trains["RG"],trains["Rm"]):
        assert np.array_equal(rte,gte) and np.array_equal(rte,mte)
        assert all(np.sum(y[gtr]==c)==np.sum(y[mtr]==c) for c in (0,1))
        assert all(abs(t[i]-t[j])>=1.004 for i in gtr for j in gte)
    assert np.array_equal(purged(np.array([0]),np.array([1]),np.array([0.,0.]),np.array(["a","b"]),1),[0])
    # A small constructed LDA signal exercises score orientation and within-cell AUC.
    yy=np.tile([0,1],100)
    xx=np.column_stack([yy,np.arange(200)%7])
    gg=np.arange(200)//20
    val=evaluate(xx,yy,gg,c_splits(gg,0),"P2")
    assert val["auc"]==1 and val["within_auc"]==1 and not val["flags"]
    zero=evaluate(np.zeros((200,2)),yy,gg,c_splits(gg,0),"P2")
    assert zero["auc"] is None and zero["flags"]
    assert run_key("9")<run_key("10")
    print("AUDIT SELFTEST PASS: A/B/C, empty, C blocks/tail, RG/Rm matching, cross-run isolation, AUC, constant scores")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dataset",choices=sorted(SPEC),nargs="?")
    ap.add_argument("subject",type=int,nargs="?")
    ap.add_argument("output",nargs="?")
    ap.add_argument("--null",action="store_true")
    ap.add_argument("--selftest",action="store_true")
    args=ap.parse_args()
    if args.selftest: selftest(); return
    if args.dataset is None or args.subject is None or args.output is None:
        ap.error("required: <dataset> <subject> <output.json> [--null]")
    outpath=Path(args.output).resolve()
    if not (outpath.is_relative_to(OUTROOT) or outpath.is_relative_to(WORK)):
        ap.error("output must be inside authorized replication or task work directory")
    install_io_guard()
    try:
        result=execute(args.dataset,args.subject,args.null)
    except Exception as e:
        result={"schema":"m13-independent-v1","dataset":args.dataset,"subject":args.subject,
                "status":"job_error","error_type":type(e).__name__,"error":str(e)}
        outpath.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
        print(json.dumps(result,ensure_ascii=False),flush=True)
        raise
    outpath.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    # Engineering-only smoke log; AUC values remain sealed in independent JSON.
    print(json.dumps({"dataset":args.dataset,"subject":args.subject,"status":result["status"],
                      "flags":result["flags"],"elapsed_s":result["elapsed_s"],
                      "peak_rss_kib":result["peak_rss_kib"],"output":str(outpath)},ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
