"""M15 session validation and equal-weight subject/dataset aggregation."""
import os
for _k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[_k]="1"
os.environ["HF_HUB_OFFLINE"]="1"
import argparse
import copy
import json
from pathlib import Path
import numpy as np
from scipy.stats import t as student_t
from sklearn.model_selection import StratifiedKFold
from rep_session import (CVS,CONSTRUCTIONS,IntegrityError,require,seed,structure,select,
                         balance,write_json,sha,PREREG_HASH,LIST_HASH)


def close(a,b):
    require(np.isfinite(a) and np.isfinite(b) and np.isclose(a,b,rtol=0,atol=1e-12), "stored/recomputed value mismatch")


def validate_folds(record,y,segments,cv,random_state,trial_ids=None):
    folds=record["folds"]
    require(len(folds)==(4 if cv=="shuffled" else 2), "missing folds")
    if cv=="shuffled":
        expected=list(StratifiedKFold(4,shuffle=True,random_state=random_state).split(np.zeros(len(y)),y))
    else:
        expected=[(np.flatnonzero(segments>=2),np.flatnonzero(segments<2)),
                  (np.flatnonzero(segments<2),np.flatnonzero(segments>=2))]
    assignment=np.full(len(y),-1,dtype=int)
    for ix,(f,(tr,te)) in enumerate(zip(folds,expected)):
        require(f["train"]==tr.tolist() and f["test"]==te.tolist(), "wrong fold allocation")
        require(not set(tr)&set(te), "trial overlap")
        require(np.bincount(y[tr],minlength=2).min()>=(6 if cv=="shuffled" else 4), "train class count")
        require(np.bincount(y[te],minlength=2).min()>=(2 if cv=="shuffled" else 4), "test class count")
        require(np.isfinite(f["auc"]) and 0<=f["auc"]<=1, "invalid fold AUC")
        require(bool(f["scaler_mean"]) and np.isfinite(f["scaler_mean"]).all()
                and len(f["n_iter"])==1 and all(0<n<=1000 for n in f["n_iter"]), "invalid fit evidence")
        if trial_ids is not None:
            require(f["train_ids"]==[trial_ids[j] for j in tr] and f["test_ids"]==[trial_ids[j] for j in te], "fold ID mismatch")
        assignment[te]=ix
    close(record["auc"],np.mean([f["auc"] for f in folds]))
    if "fold_assignment" in record:
        require(record["fold_assignment"]==assignment.tolist(), "assignment mismatch")


def validate_session(obj):
    try:
        require(obj["schema"]=="m15-independent-v1", "unknown schema")
        trials=obj["trials"];z=structure(trials)
        require(obj["structure"]==z, "structure evidence mismatch")
        require([t["index"] for t in trials]==list(range(len(trials))), "index mismatch")
        require(len({t["id"] for t in trials})==len(trials), "duplicate ID")
        for trial in trials:
            require(trial["usable"]==(trial["condition"] in (0,1) and not trial["bad"] and trial.get("in_bounds",True)), "usable flag mismatch")
        if obj["status"]=="structural_exclusion":
            require(not z["eligible"], "false structural exclusion")
            return
        require(obj["status"]=="complete" and z["eligible"], "not a complete admitted session")
        require(all(obj["checks"].get(k) is True for k in ("converged","finite","nonconstant","reread")), "failed direct check")
        require(len(obj["repetitions"])==20, "missing repetitions")
        key=(obj["dataset"],obj["subject"],obj["session"])
        for r,repeat in enumerate(obj["repetitions"]):
            require(set(repeat)==set(CONSTRUCTIONS), "missing construction")
            for c in CONSTRUCTIONS:
                rec=repeat[c];ids,y,seg=select(trials,z["k"],key,r,c)
                require(rec["indices"]==ids.tolist() and rec["labels"]==y.tolist() and rec["segments"]==seg.tolist(), "sample/label mismatch")
                require(rec["trial_ids"]==[trials[j]["id"] for j in ids], "trial ID mismatch")
                require(rec["balance"]==balance(trials,ids,z["segments"]), "balance evidence mismatch")
                require(set(rec["cv"])==set(CVS), "missing CV")
                for cv in CVS:
                    validate_folds(rec["cv"][cv],y,seg,cv,seed(*key,str(r),c,"cv")%2**31,rec["trial_ids"])
        for c in CONSTRUCTIONS:
            base=obj["repetitions"][0][c];seg=np.asarray(base["segments"])
            for cv in CVS:
                close(obj["aucs"][c][cv],np.mean([r[c]["cv"][cv]["auc"] for r in obj["repetitions"]]))
                values=obj["permutations"][c][cv]
                require(len(values)==20, "missing permutation")
                for j,rec in enumerate(values):
                    rng=np.random.default_rng(seed(*key,c,cv,"perm",str(j)))
                    y=np.asarray(base["labels"],dtype=int)
                    if cv=="shuffled": y=rng.permutation(y)
                    else:
                        for half in (seg<2,seg>=2):y[half]=rng.permutation(y[half])
                    require(rec["labels"]==y.tolist(), "permutation labels mismatch")
                    validate_folds(rec,y,seg,cv,seed(*key,c,cv,"permcv",str(j))%2**31)
                close(obj["permutation_mean"][c][cv],np.mean([v["auc"] for v in values]))
        for cv in CVS:close(obj["delta"][cv],obj["aucs"]["B"][cv]-obj["aucs"]["C"][cv])
        close(obj["D"],obj["delta"]["shuffled"]-obj["delta"]["blockpair"])
    except (KeyError,ValueError,TypeError,IndexError) as exc:
        raise IntegrityError("malformed session result: "+str(exc)) from exc


def classify(lo,hi):
    require(np.isfinite([lo,hi]).all() and lo<=hi, "invalid interval")
    delta=.03
    if lo>-delta and hi<delta:
        if lo>0:return "正向，但等效范围内"
        if hi<0:return "反向，但等效范围内"
        return "实用等效于 0"
    if lo>delta:return "正向，超过实质阈"
    if lo>0:return "正向，是否达实质阈不确定"
    if hi<-delta:return "反向，超过实质阈"
    if hi<0:return "反向，是否达实质阈不确定"
    return "方向不确定"


def interval(values,key):
    values=np.asarray(values,dtype=float)
    require(np.isfinite(values).all(), "nonfinite subject delta")
    n=len(values)
    if n==0:return dict(n=0,mean=None,sd=None,t_interval=None,bootstrap_interval=None,category="数据不全")
    mean=float(values.mean())
    if n<2:return dict(n=n,mean=mean,sd=None,t_interval=None,bootstrap_interval=None,category="数据不全")
    sd=float(values.std(ddof=1));half=float(student_t.ppf(1-.05/8,n-1)*sd/np.sqrt(n))
    lo,hi=mean-half,mean+half
    rng=np.random.default_rng(seed(*key,"bootstrap"))
    # 10,000 resamples of subjects; bounded batches independent of dataset size.
    bs=np.concatenate([values[rng.integers(0,n,size=(1000,n))].mean(axis=1) for _ in range(10)])
    ci=np.quantile(bs,[.05/8,1-.05/8]).tolist()
    return dict(n=n,mean=mean,sd=sd,t_interval=[lo,hi],bootstrap_interval=ci,
                confidence=1-.05/4,bootstrap_repetitions=10000,category=classify(lo,hi))


def nested_mean(values):
    first=values[0]
    if isinstance(first,dict):return {k:nested_mean([v[k] for v in values]) for k in first}
    return np.mean(np.asarray(values),axis=0).tolist()


def subject_summary(sessions):
    delta={cv:float(np.mean([s["delta"][cv] for s in sessions])) for cv in CVS}
    return dict(delta=delta,D=delta["shuffled"]-delta["blockpair"],
                aucs=nested_mean([s["aucs"] for s in sessions]),
                permutation_mean=nested_mean([s["permutation_mean"] for s in sessions]),
                balance={c:nested_mean([{k:v for k,v in nested_mean([r[c]["balance"] for r in s["repetitions"]]).items()
                                       if k!="run_proportion"} for s in sessions]) for c in CONSTRUCTIONS})


def aggregate(records,expected,dataset,cohort="confirm",original_ids=None,groups=None,widths=None,validate=True):
    require(dataset in ("ds003523","ds004117"), "invalid dataset")
    original_ids=original_ids or {};groups=groups or {}
    # All aliases of a duplicated natural-person identity are excluded, not silently merged.
    aliases={}
    for sub,oid in original_ids.items():
        if oid not in (None,"","n/a"):aliases.setdefault(str(oid),[]).append(sub)
    conflicts={sub for subs in aliases.values() if len(subs)>1 for sub in subs}
    expected={sub:list(sessions) for sub,sessions in expected.items()}
    require(bool(expected), "empty cohort manifest")
    seen={}
    for rec in records:
        require(rec["dataset"]==dataset and rec["subject"] in expected, "foreign dataset or subject/cohort")
        require(rec["session"] in expected[rec["subject"]], "unexpected session")
        key=(rec["subject"],rec["session"])
        require(key not in seen, "duplicate session (sensitivity cannot be mixed into primary)")
        if validate:validate_session(rec)
        seen[key]=rec
    subjects={};descriptive={};exclusions=[];missing=[];complete_sessions=0;eligible_denominator=0
    for sub,sessions in expected.items():
        good=[];excluded=[];absent=[]
        for ses in sessions:
            rec=seen.get((sub,ses))
            if rec is None:
                absent.append(ses);missing.append(dict(subject=sub,session=ses,reason="missing"))
                eligible_denominator+=1
            elif rec["status"]=="structural_exclusion":excluded.append(ses)
            else:good.append(rec);complete_sessions+=1;eligible_denominator+=1
        info=dict(valid_sessions=len(good),expected_sessions=sessions,completed_sessions=[r["session"] for r in good],
                  structurally_excluded_sessions=excluded,missing_sessions=absent,identity_conflict=sub in conflicts)
        if good:descriptive[sub]=dict(**info,**subject_summary(good))
        if len(good)==len(sessions) and sub not in conflicts:subjects[sub]=dict(**info,**subject_summary(good))
        else:exclusions.append(dict(subject=sub,**info))
    n_expected=sum(sub not in conflicts for sub in expected)
    subject_fraction=len(subjects)/n_expected if n_expected else 0
    session_fraction=complete_sessions/eligible_denominator if eligible_denominator else 0
    complete=subject_fraction>=.8 and session_fraction>=.8
    estimates={}
    for cv in CVS:
        estimate=interval([r["delta"][cv] for r in subjects.values()],(dataset,cohort,cv))
        estimate["interval_category"]=estimate["category"]
        if not complete:estimate["category"]="数据不全"
        estimates[cv]=estimate
    permutations={}
    for c in CONSTRUCTIONS:
        permutations[c]={}
        for cv in CVS:
            value=float(np.mean([r["permutation_mean"][c][cv] for r in subjects.values()])) if subjects else None
            width=None if widths is None else widths[c][cv]
            if width is not None:require(np.isfinite(width) and width>=0, "invalid reference width")
            diagnostic=("not_evaluated_missing_reference_widths" if width is None else
                        "no_eligible_subjects" if value is None else "需诊断" if abs(value-.5)>width else "within_reference")
            permutations[c][cv]=dict(mean=value,w=width,status=diagnostic)
    # Run proportions: repetition -> session, then simple mean over sessions having that run.
    run_balance={}
    all_good=[seen[sub,ses] for sub in subjects for ses in expected[sub]]
    for c in CONSTRUCTIONS:
        run_ids=sorted({run for rec in all_good for run in rec["repetitions"][0][c]["balance"]["run_proportion"]},key=int)
        run_balance[c]={}
        for run in run_ids:
            vals=[float(np.mean([r[c]["balance"]["run_proportion"][run] for r in rec["repetitions"]]))
                  for rec in all_good if run in rec["repetitions"][0][c]["balance"]["run_proportion"]]
            run_balance[c][run]=dict(mean=float(np.mean(vals)),sessions=len(vals))
    stratified={}
    if dataset=="ds003523":
        for group in ("0","1"):
            people=[r for sub,r in subjects.items() if str(groups.get(sub))==group]
            stratified[group]={cv:dict(n=len(people),mean=float(np.mean([r["delta"][cv] for r in people])) if people else None,
                                      sd=float(np.std([r["delta"][cv] for r in people],ddof=1)) if len(people)>1 else None) for cv in CVS}
    phases={ses:{cv:dict(n=len(vals),mean=float(np.mean(vals)) if vals else None,
                         sd=float(np.std(vals,ddof=1)) if len(vals)>1 else None)
                 for cv in CVS for vals in [[seen[sub,ses]["delta"][cv] for sub in subjects if ses in expected[sub]]]}
            for ses in sorted({s for ss in expected.values() for s in ss})}
    return dict(schema="m15-independent-aggregate-v1",dataset=dataset,cohort=cohort,
                integrity=dict(subject_fraction=subject_fraction,session_fraction=session_fraction,
                               complete=complete,expected_subjects=n_expected,eligible_session_denominator=eligible_denominator,
                               unknown_missing_in_denominator=len(missing)),
                subjects=subjects,descriptive_remaining_sessions=descriptive,exclusions=exclusions,missing=missing,
                estimates=estimates,permutations=permutations,
                balance={c:nested_mean([r["balance"][c] for r in subjects.values()]) for c in CONSTRUCTIONS} if subjects else {},
                run_balance=run_balance,stratified=stratified,session_phases=phases,
                interpretation="Specified constructions only; no causal, individual, clinical or cross-dataset inference.")


def selftest():
    # Summary fixtures test aggregation separately from model estimation; no EEG and no printed scores.
    def rec(sub,ses,value,status="complete"):
        rr={c:{"balance":dict(segment_relative_position=[.5]*4,previous=dict(L=.3,H=.3,other=.3,none=.1),
                              run_proportion={"1":1.0},run_boundary_distance=5.0,original_index_mean=20.0)} for c in CONSTRUCTIONS}
        return dict(dataset="ds003523",subject=sub,session=ses,status=status,
                    delta={cv:value for cv in CVS},D=0.0,
                    aucs={c:{cv:.5+(value if c=="B" else 0) for cv in CVS} for c in CONSTRUCTIONS},
                    permutation_mean={c:{cv:.5 for cv in CVS} for c in CONSTRUCTIONS},repetitions=[copy.deepcopy(rr) for _ in range(20)])
    expected={f"sub-{i:03d}":["ses-01","ses-02","ses-03"] for i in range(1,6)}
    records=[rec(sub,ses,.1) for sub,ss in expected.items() for ses in ss]
    out=aggregate(records,expected,"ds003523",validate=False)
    require(all(r["category"]=="正向，超过实质阈" for r in out["estimates"].values()), "known positive effect")
    require(len(out["subjects"])==5, "subject count")
    for r in records:r["delta"]={cv:0.0 for cv in CVS}
    out=aggregate(records,expected,"ds003523",validate=False)
    require(all(r["category"]=="实用等效于 0" for r in out["estimates"].values()), "known null effect")
    out=aggregate(records[:-1],expected,"ds003523",validate=False)
    require("sub-005" not in out["subjects"] and out["descriptive_remaining_sessions"]["sub-005"]["valid_sessions"]==2, "missing session")
    records[-1]["status"]="structural_exclusion"
    out=aggregate(records,expected,"ds003523",validate=False)
    require("sub-005" not in out["subjects"] and len(out["subjects"])==4, "whole-person exclusion")
    out=aggregate(records[:-4],expected,"ds003523",validate=False)
    require(not out["integrity"]["complete"] and out["estimates"]["shuffled"]["category"]=="数据不全", "completeness gate")
    uneven={**{f"sub-{i:03d}":["ses-01"] for i in range(1,5)},"sub-005":[f"ses-{i:02d}" for i in range(1,21)]}
    partial=[rec(f"sub-{i:03d}","ses-01",0) for i in range(1,5)]
    out=aggregate(partial,uneven,"ds003523",validate=False)
    require(out["integrity"]["subject_fraction"]>=.8 and out["integrity"]["session_fraction"]<.8
            and not out["integrity"]["complete"],"independent session completeness gate")
    out=aggregate(records,expected,"ds003523",original_ids={"sub-001":"same","sub-002":"same"},validate=False)
    require("sub-001" not in out["subjects"] and "sub-002" not in out["subjects"], "identity aliases")
    for bad in (records+[records[0]],records+[rec("sub-999","ses-01",0)]):
        try:aggregate(bad,expected,"ds003523",validate=False)
        except IntegrityError:pass
        else:raise IntegrityError("foreign/duplicate records accepted")
    bounds=[(.001,.02,"正向，但等效范围内"),(-.02,-.001,"反向，但等效范围内"),(-.02,.02,"实用等效于 0"),
            (.031,.05,"正向，超过实质阈"),(.03,.05,"正向，是否达实质阈不确定"),
            (-.05,-.031,"反向，超过实质阈"),(-.05,-.03,"反向，是否达实质阈不确定"),
            (-.03,.03,"方向不确定"),(0,.03,"方向不确定"),(0,.02,"实用等效于 0"),(-.02,0,"实用等效于 0")]
    for lo,hi,label in bounds:require(classify(lo,hi)==label,"classification boundary")
    v=interval([-.02,.0,.02],("test",))
    half=student_t.ppf(1-.05/8,2)*.02/np.sqrt(3)
    require(np.allclose(v["t_interval"],[-half,half]),"manual t interval")
    require(interval([-.02,0,.02],("test",))["bootstrap_interval"]==v["bootstrap_interval"],"bootstrap deterministic")
    print("PASS: known positive effect, null effect, missing session, whole-person structural exclusion")
    print("PASS: completeness gates, duplicate/foreign subjects, natural-person identity conflicts")
    print("PASS: ordered classification boundaries, manual t interval, deterministic subject bootstrap")
    print("PASS: aggregate synthetic selftest (summary fixtures; full session validation tested separately)")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selftest",action="store_true");p.add_argument("--manifest",type=Path)
    p.add_argument("--dataset",choices=("ds003523","ds004117"));p.add_argument("--cohort",default="confirm",choices=("confirm","dev_prerun"))
    p.add_argument("--input-dir",type=Path);p.add_argument("--output",type=Path)
    p.add_argument("--reference-widths",type=Path,help="optional independent widths JSON; no frozen result file is read")
    p.add_argument("--drop-run",type=int,help="sensitivity replacement run; separate invocation/output")
    args=p.parse_args()
    if args.selftest:selftest();return
    if not all((args.manifest,args.dataset,args.input_dir,args.output)):p.error("manifest, dataset, input-dir, output required")
    manifest=json.loads(args.manifest.read_text())
    require(manifest["subject_lists_sha256"]==LIST_HASH and manifest["prereg_sha256"]==PREREG_HASH,"manifest frozen identity mismatch")
    expected=manifest[args.dataset][args.cohort]
    records=[]; sources=[]
    for sub,sessions in expected.items():
        for ses in sessions:
            suffix=f".drop-run-{args.drop_run}" if args.drop_run is not None and args.dataset=="ds004117" and sub==("sub-010" if args.drop_run==1 else "sub-022" if args.drop_run==4 else "") else ""
            path=args.input_dir/f"{sub}_{ses}{suffix}.json"
            if path.exists():
                obj=json.loads(path.read_text())
                require(not obj.get("synthetic",False),"synthetic output cannot enter a real-data aggregate")
                require((obj["dataset"],obj["subject"],obj["session"],obj.get("drop_run"))==(args.dataset,sub,ses,args.drop_run if suffix else None),"canonical path/identity mismatch")
                require(obj["provenance"]["prereg_sha256"]==PREREG_HASH and obj["provenance"]["subject_lists_sha256"]==LIST_HASH,"session frozen identity mismatch")
                records.append(obj);sources.append(dict(path=str(path),sha256=sha(path)))
    fingerprints={r["provenance"]["implementation_sha256"] for r in records}
    require(len(fingerprints)<=1,"mixed session implementation versions: rerun all")
    environments={tuple(r["provenance"][k] for k in ("python","numpy","scipy","sklearn","mne")) for r in records}
    require(len(environments)<=1,"mixed runtime versions: rerun all")
    width=None
    if args.reference_widths:width=json.loads(args.reference_widths.read_text())[args.dataset]
    result=aggregate(records,expected,args.dataset,args.cohort,manifest.get("original_ids"),manifest.get("groups"),width)
    result.update(sources=sources,manifest_sha256=sha(args.manifest),implementation_sha256=sha(__file__),
                  session_implementation_sha256=list(fingerprints),drop_run=args.drop_run,
                  controls_basis="Frozen preregistration section 4.1 reports post-result supplementary synthetic acceptance; independent selftests are engineering tests only.")
    write_json(args.output,result)
    print("Written aggregate engineering status")


if __name__=="__main__":main()
