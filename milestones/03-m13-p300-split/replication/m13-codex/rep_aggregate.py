#!/usr/bin/env python3
"""Independent preregistration-only M13 statistics. No imports from formal code."""
import argparse
import copy
import json
import math
from pathlib import Path
import sys
import numpy as np
from scipy.stats import norm, t

SIZES = {"BNCI2014_008": 8, "BNCI2014_009": 10, "BI2013a": 24,
         "BNCI2015_003": 10, "Huebner2017": 13, "Lee2019_ERP": 54}
VERSIONS = {"mne":"1.13.2","moabb":"1.7.2","scikit-learn":"1.9.1","pyriemann":"0.12"}
HASH = "ed0ed0aec0be3f5bfd1e936ab4806ae442b1ba085ef6096d338595e5771df542"

def classify(lo, hi):
    if not (math.isfinite(lo) and math.isfinite(hi) and lo <= hi):
        raise ValueError("invalid interval")
    if lo > .01:
        return "有实质虚高"
    if lo > -.01 and hi < .01:
        return "虚高可忽略"
    if 0 < lo <= .01 and hi >= .01:
        return "有正向差异，量级未定"
    if hi < -.01:
        return "C 实质高于 R"
    return "不确定"

def interval(groups, single=False):
    """Centered, corrected percentile bootstrap; fixed dataset weights."""
    rng = np.random.RandomState(20261108)
    draws = np.zeros(10000)
    point = 0.
    for name in sorted(groups):
        x = np.asarray(groups[name], dtype=float)
        if len(x) < 2 or not np.isfinite(x).all():
            raise ValueError("interval requires >=2 finite subjects/dataset")
        mu = float(x.mean())
        dev = x[rng.randint(0, len(x), (10000, len(x)))].mean(axis=1) - mu
        dev *= np.sqrt(len(x)/(len(x)-1))
        if single:
            if len(groups) != 1:
                raise ValueError("single-dataset t correction needs one dataset")
            dev *= t.ppf(.9875, len(x)-1)/norm.ppf(.9875)
        draws += mu + dev
        point += mu
    draws /= len(groups)
    q = np.quantile(draws, [.0125, .9875])
    return {"mean":point/len(groups), "ci975":q.tolist(),
            "n":{k:len(v) for k,v in sorted(groups.items())}}

def summarize(groups, main=False):
    per = {}
    for d, x in sorted(groups.items()):
        if len(x) >= 2:
            r = interval({d:x}, single=True)
            r["pooled"] = len(x) >= 5
            if main:
                r["category"] = classify(*r["ci975"])
            per[d] = r
    eligible = {d:x for d,x in groups.items() if len(x) >= 5}
    pooled = None
    if len(eligible) >= (3 if main else 1):
        pooled = interval(eligible, single=(len(eligible)==1))
        if main:
            pooled["category"] = classify(*pooled["ci975"])
            high = [d for d,r in per.items() if r.get("category")=="有实质虚高"]
            pooled["heterogeneity_note"] = (
                "虚高依赖数据集，在 " + "、".join(high) + " 上 > 0.01"
                if high and pooled["category"] != "有实质虚高" else None)
    return {"per_dataset":per, "pooled":pooled,
            "eligible_datasets":sorted(eligible),
            "status":"ok" if pooled else "不足主合并门槛" if main else "无合并区间"}

def finite_tree(obj):
    if isinstance(obj,float) and not math.isfinite(obj):
        raise ValueError("non-finite JSON number")
    if isinstance(obj,dict):
        for v in obj.values(): finite_tree(v)
    if isinstance(obj,list):
        for v in obj: finite_tree(v)

def validate_record(r):
    finite_tree(r)
    if r.get("schema") != "m13-independent-v1" or r.get("prereg_sha256") != HASH:
        raise ValueError("unknown schema/preregistration")
    d, s = r["dataset"], r["subject"]
    if d not in SIZES or s not in range(2,SIZES[d]+1):
        raise ValueError("development/invalid subject in confirmation aggregation")
    if r.get("mode") != "confirmation" or r.get("cv_seeds") != list(range(5)):
        raise ValueError("engineering mode or incorrect seeds")
    if r.get("versions") != VERSIONS:
        raise ValueError("version mismatch")
    if r.get("flags"):
        raise ValueError("engineering flags: "+str(r["flags"]))
    if r["status"] not in ("ok","excluded"):
        raise ValueError("job error")
    if r["status"]=="excluded":
        if not r.get("sessions") or any(x["status"]!="excluded" for x in r["sessions"]):
            raise ValueError("unjustified excluded subject")
        return
    kept=[x for x in r["sessions"] if x["status"]=="ok"]
    if not kept:
        raise ValueError("ok subject without sessions")
    if any(x["status"] not in ("ok","excluded") for x in r["sessions"]):
        raise ValueError("invalid session status")
    for p in ("P1","P2"):
        for arm in ("R","C"):
            v=r["subject_results"][p]["auc"].get(arm)
            if v is None or not 0<=v<=1:
                raise ValueError("missing/out-of-range main AUC")
        if not math.isclose(r["subject_results"][p]["delta"]["R_minus_C"],
                            r["subject_results"][p]["auc"]["R"]-r["subject_results"][p]["auc"]["C"],
                            abs_tol=1e-12):
            raise ValueError("inconsistent delta")
    null=r.get("null")
    if null is None or null["session_status"] != {x["session"]:x["status"] for x in r["sessions"]}:
        raise ValueError("negative control absent/session mismatch")
    if null.get("repetitions") != list(range(5)) or null.get("flags"):
        raise ValueError("negative-control repetitions/flags")
    for p in ("P1","P2"):
        vals=null["subject_results"][p]
        if any(vals.get(a) is None or not 0<=vals[a]<=1 for a in ("R","C")):
            raise ValueError("invalid negative-control AUC")
        if not math.isclose(vals["delta"], vals["R"]-vals["C"], abs_tol=1e-12):
            raise ValueError("inconsistent null delta")

def aggregate(records, missing=None, datasets=None):
    datasets = sorted(SIZES if datasets is None else datasets)
    if set(datasets)-SIZES.keys():
        raise ValueError("unknown dataset")
    expected={(d,s) for d in datasets for s in range(2,SIZES[d]+1)}
    missing = missing or []
    absent={}
    for m in missing:
        k=(m["dataset"],m["subject"])
        if k not in expected or k in absent or not m.get("reason"):
            raise ValueError("invalid missing list")
        absent[k]=m["reason"]
    seen={}
    for r in records:
        validate_record(r)
        k=(r["dataset"],r["subject"])
        if k not in expected or k in seen or k in absent:
            raise ValueError("duplicate/unexpected/missing subject has file")
        seen[k]=r
    if expected != set(seen)|set(absent):
        raise ValueError("undeclared missing subjects: "+str(sorted(expected-set(seen)-set(absent))))
    valid=sorted((r for r in seen.values() if r["status"]=="ok"),key=lambda r:(r["dataset"],r["subject"]))
    main={}
    for p in ("P1","P2"):
        g={d:[r["subject_results"][p]["delta"]["R_minus_C"]
              for r in valid if r["dataset"]==d] for d in datasets}
        main[p]=summarize(g, main=True)
    included=main["P1"]["eligible_datasets"]
    secondary={}
    for p in ("P1","P2"):
        secondary[p]={}
        for key in ("Rm_minus_RG","within_R_minus_C","R3_minus_C3"):
            scope=["BNCI2014_009"] if key=="R3_minus_C3" and "BNCI2014_009" in datasets else included if key!="R3_minus_C3" else []
            groups={}
            for d in scope:
                groups[d]=[r["subject_results"][p]["delta"][key] for r in valid
                           if r["dataset"]==d and r["subject_results"][p]["delta"].get(key) is not None]
            secondary[p][key]=summarize(groups)
    # Do not gate controls on bootstrap intervals.
    controls={}
    abnormal=False
    for p in ("P1","P2"):
        per={}
        for d in datasets:
            rows=[r["null"]["subject_results"][p] for r in valid if r["dataset"]==d]
            if not rows: continue
            mu={a:float(np.mean([x[a] for x in rows])) for a in ("R","C","delta")}
            mu["abnormal"]=abs(mu["delta"])>.02 or max(abs(mu[a]-.5) for a in ("R","C"))>.03
            mu["pooled"]=d in included
            per[d]=mu
        pooled=None
        if included:
            pooled={a:float(np.mean([per[d][a] for d in included])) for a in ("R","C","delta")}
            pooled["abnormal"]=abs(pooled["delta"])>.01 or max(abs(pooled[a]-.5) for a in ("R","C"))>.02
            abnormal |= pooled["abnormal"] or any(per[d]["abnormal"] for d in included)
        controls[p]={"per_dataset":per,"pooled":pooled}
    if abnormal:
        return {"schema":"m13-independent-aggregate-v1",
                "status":"对照异常：先排查；未授权自动放行",
                "control_abnormal":True, "main":None, "secondary":None,
                "negative_control":controls,"missing":missing,
                "note":"Main estimates withheld until control investigation; no automatic release."}
    return {"schema":"m13-independent-aggregate-v1",
            "status":"对照异常：先排查；未授权自动放行" if abnormal else
                     "不足三个数据集，不出主结论" if len(included)<3 else "ok",
            "control_abnormal":bool(abnormal), "main":main,"secondary":secondary,
            "negative_control":controls, "missing":missing,
            "excluded":[[r["dataset"],r["subject"]] for r in records if r["status"]=="excluded"],
            "subject_table":[{"dataset":r["dataset"],"subject":r["subject"],
                              "results":r["subject_results"]} for r in valid]}

def synthetic(d,s,effect):
    pr={"auc":{"R":.7+effect,"C":.7},
        "delta":{"R_minus_C":effect,"within_R_minus_C":effect,
                 "Rm_minus_RG":None,"R3_minus_C3":effect if d=="BNCI2014_009" else None}}
    return {"schema":"m13-independent-v1","prereg_sha256":HASH,"dataset":d,"subject":s,
            "mode":"confirmation","cv_seeds":list(range(5)), "versions":VERSIONS.copy(),
            "status":"ok","flags":[],"sessions":[{"session":"0","status":"ok"}],
            "subject_results":{p:copy.deepcopy(pr) for p in ("P1","P2")},
            "null":{"repetitions":list(range(5)),"session_status":{"0":"ok"},"flags":[],
                    "subject_results":{p:{"R":.5,"C":.5,"delta":0.} for p in ("P1","P2")}}}

def selftest():
    ds=["BNCI2014_008","BNCI2014_009","BNCI2015_003"]
    def rows(e): return [synthetic(d,s,e) for d in ds for s in range(2,SIZES[d]+1)]
    x=aggregate(rows(.03),datasets=ds)
    assert x["main"]["P1"]["pooled"]["mean"] == .03
    assert x["main"]["P1"]["pooled"]["category"]=="有实质虚高"
    assert np.allclose(x["main"]["P1"]["pooled"]["ci975"],[.03,.03])
    print("PASS known positive effect + exact CI")
    x=aggregate(rows(0),datasets=ds)
    assert x["main"]["P2"]["pooled"]["category"]=="虚高可忽略"
    print("PASS known zero effect + equivalence")
    one=[synthetic(ds[0],s,.03) for s in range(2,9)]
    assert aggregate(one,datasets=ds[:1])["main"]["P1"]["pooled"] is None
    assert aggregate(one,datasets=ds[:1])["main"]["P1"]["per_dataset"][ds[0]]["category"]=="有实质虚高"
    print("PASS single-dataset downgrade")
    try: aggregate(rows(0)[1:],datasets=ds)
    except ValueError as e: assert "undeclared missing" in str(e)
    else: raise AssertionError("undeclared missing accepted")
    miss=[{"dataset":ds[0],"subject":2,"reason":"synthetic missing"}]
    aggregate(rows(0)[1:],missing=miss,datasets=ds)
    print("PASS missing subject rejected / declared missing accepted")
    for lo,hi,label in [(.01,.02,"有正向差异，量级未定"),(-.01,.009,"不确定"),
                         (-.02,-.01,"不确定"),(0,.01,"不确定"),(-.03,-.011,"C 实质高于 R")]:
        assert classify(lo,hi)==label
    # Exact bootstrap dispersion check by independently enumerating sampled means.
    z=np.array([-.02,0,.03,.08,.1])
    rng=np.random.RandomState(20261108)
    b=z[rng.randint(0,5,(10000,5))].mean(1)
    q=np.quantile(z.mean()+(b-z.mean())*np.sqrt(5/4)*t.ppf(.9875,4)/norm.ppf(.9875),[.0125,.9875])
    assert np.allclose(interval({"x":z},single=True)["ci975"],q)
    print("PASS strict category boundaries + small-sample t correction")
    r=rows(0); r[0]["null"]["subject_results"]["P1"]={"R":.9,"C":.9,"delta":0}
    assert aggregate(r,datasets=ds)["control_abnormal"]
    assert aggregate(r,datasets=ds)["main"] is None
    for mutate in ("dev","seed","version","flag","null"):
        r=rows(0)
        if mutate=="dev": r[0]["subject"]=1
        elif mutate=="seed": r[0]["cv_seeds"]=[0]
        elif mutate=="version": r[0]["versions"]={}
        elif mutate=="flag": r[0]["flags"]=["constant"]
        else: r[0]["null"]["session_status"]={}
        try: aggregate(r,datasets=ds)
        except ValueError: pass
        else: raise AssertionError("accepted "+mutate)
    print("PASS control OR gates + development/seed/version/flags/session guards")
    g={"a":[.01]*5,"b":[.03]*10}
    assert np.isclose(interval(g)["mean"],.02)
    assert summarize({"a":[.02]*4})["per_dataset"]["a"]["pooled"] is False
    assert summarize({"a":[.02]})["per_dataset"]=={}
    assert summarize({"a":[.02]*5})["pooled"]==interval({"a":[.02]*5},single=True)
    print("PASS equal dataset weights + secondary 0/1/2-4/5 subject gates")
    hh=summarize({"a":[.03]*5,"b":[0.]*5,"c":[-.03]*5},main=True)
    assert "虚高依赖数据集" in hh["pooled"]["heterogeneity_note"]
    badrows=rows(0)
    for rec in badrows:
        if rec["dataset"]==ds[0]:
            rec["null"]["subject_results"]["P2"]={"R":.54,"C":.5,"delta":.04}
    assert aggregate(badrows,datasets=ds)["control_abnormal"]
    print("PASS dataset heterogeneity wording + individual-dataset negative-control gate")
    print("SELFTEST ALL PASS")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("files",nargs="*",help="explicit independent subject JSONs (no directory scans)")
    p.add_argument("--missing",help='JSON list: [{"dataset":..., "subject":..., "reason":...}]')
    p.add_argument("--datasets",nargs="+",choices=sorted(SIZES),default=sorted(SIZES))
    p.add_argument("--output")
    p.add_argument("--selftest",action="store_true")
    args=p.parse_args()
    if args.selftest:
        selftest(); return
    try:
        result=aggregate([json.loads(Path(f).read_text()) for f in args.files],
                         json.loads(Path(args.missing).read_text()) if args.missing else None,
                         args.datasets)
    except (ValueError,KeyError,TypeError) as e:
        result={"status":"作业错误，不出判定","error":str(e)}
        code=2
    else: code=0
    txt=json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)
    if args.output: Path(args.output).write_text(txt+"\n")
    else: print(txt)
    sys.exit(code)

if __name__=="__main__":
    main()
