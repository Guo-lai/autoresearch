"""Stage 2 ONLY. Sequential real-EEG runner; never invoked during phase 1."""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime,timezone
from pathlib import Path
from rep_session import require,sha,write_json,IntegrityError
from rep_aggregate import validate_session


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--data-parent",type=Path,required=True)
    p.add_argument("--output-root",type=Path,required=True)
    p.add_argument("--authorize-real-eeg",action="store_true")
    p.add_argument("--reference-widths",type=Path)
    args=p.parse_args()
    require(args.authorize_real_eeg,"stage 2 explicit authorization switch required")
    home=Path(__file__).resolve().parent
    progress=home/"PROGRESS.md"
    require(progress.is_file(),"read phase 1 PROGRESS.md before stage 2")
    previous=progress.read_text(encoding="utf-8")
    require("DONE" in previous or "# M15 stage 2" in previous,"phase 1 not marked DONE; inspect progress before proceeding")
    manifest=json.loads(args.manifest.read_text())
    targets=[]
    for ds,cohort in (("ds003523","dev_prerun"),("ds004117","dev_prerun"),("ds004117","confirm")):
        for sub,sessions in manifest[ds][cohort].items():
            for ses in sessions:targets.append((ds,sub,ses,None))
    targets.extend([("ds004117","sub-010","ses-01",1),("ds004117","sub-022","ses-01",4)])
    ledger_path=args.output_root/"stage2_jobs.json"
    previous_ledger=home/"out_attempt1"/"stage2_jobs.json"
    ledger=json.loads(ledger_path.read_text()) if ledger_path.exists() else {
        key: dict(value, status="pending_rerun",
                  rerun_reason="attempt 1 failed during JSON serialization; writer-only fix",
                  prior_ledger=str(previous_ledger))
        for key,value in json.loads(previous_ledger.read_text()).items()
    }
    def save(status="RUNNING"):
        write_json(ledger_path,ledger)
        finished=[k for k,v in ledger.items() if v["status"] in ("complete","structural_exclusion","failed")]
        remaining=[f"{ds}/{sub}/{ses}/drop-{drop}" for ds,sub,ses,drop in targets
                   if ledger.get(f"{ds}/{sub}/{ses}/drop-{drop}",{}).get("status") not in ("complete","structural_exclusion","failed")]
        progress.write_text("# M15 stage 2\n\n状态："+status+"\n最后更新时间（UTC）："+datetime.now(timezone.utc).isoformat()+
                            "\n\n已完成对象：\n"+"\n".join("- "+k for k in finished)+"\n\n未完成对象：\n"+
                            "\n".join("- "+k for k in remaining)+"\n\n产物与 sha256：见 "+str(ledger_path)+
                            "\n账本sha256："+sha(ledger_path)+"\n派遣：<run-id>；历史第1次失败保存在out_attempt1/，本单每对象仅第2次。\n外部资源：无 Modal；本月花费：未查；WSL 后台控制 PID="+str(os.getpid())+
                            "\n控制进程身份与日志：见 "+str(args.output_root/"stage2_controller.json")+"\n下一步：先核对 PID 启动时间和命令行、stage2_jobs.json 和日志，不重复提交在跑对象。\n",encoding="utf-8")
    controller_path=args.output_root/"stage2_controller.json"
    controller=dict(pid=os.getpid(),started_utc=datetime.now(timezone.utc).isoformat(),
                    start_ticks=Path("/proc/self/stat").read_text().split(") ",1)[1].split()[19],
                    command=Path("/proc/self/cmdline").read_bytes().replace(b"\0",b" ").decode(),
                    log=str(args.output_root/"stage2.log"),status="RUNNING",
                    interpreter=sys.executable,tmpdir=os.environ.get("TMPDIR"),
                    implementation_sha256=sha(home/"rep_session.py"),driver_sha256=sha(__file__))
    write_json(controller_path,controller)
    save()
    session_hash=sha(home/"rep_session.py")
    for ds,sub,ses,drop in targets:
        job=f"{ds}/{sub}/{ses}/drop-{drop}"
        suffix=f".drop-run-{drop}" if drop is not None else ""
        out=args.output_root/ds/f"{sub}_{ses}{suffix}.json"
        old=ledger.get(job,{})
        if old.get("status")=="running":
            proc=Path("/proc")/str(old["pid"])
            if proc.exists():
                start=proc.joinpath("stat").read_text().split(") ",1)[1].split()[19]
                command=proc.joinpath("cmdline").read_bytes().replace(b"\0",b" ").decode(errors="replace")
                require(not (old.get("start_ticks")==start and "rep_session.py" in command and sub in command),
                        "existing session still running; inspect PID/start/command/log, do not resubmit")
        if out.exists():
            obj=json.loads(out.read_text());validate_session(obj)
            require(not obj.get("synthetic",False),"cannot resume a synthetic result as real data")
            require(obj["provenance"]["implementation_sha256"]==session_hash,"code changed: all completed objects must be rerun in a new output root")
            require((obj["dataset"],obj["subject"],obj["session"],obj.get("drop_run"))==(ds,sub,ses,drop),"resume object identity mismatch")
            ledger[job]=dict(status=obj["status"],path=str(out),sha256=sha(out));save();continue
        out.parent.mkdir(parents=True,exist_ok=True)
        cmd=[sys.executable,str(home/"rep_session.py"),ds,sub,ses,str(args.data_parent/ds),str(out),"--allow-real-eeg"]
        if drop is not None:cmd.extend(["--drop-run",str(drop)])
        log=out.with_suffix(".log")
        history=list(old.get("attempts",[]))
        for attempt in range(1):
            current_attempt=len(history)+1
            with log.open("a",encoding="utf-8") as stream:
                attempt_started=time.monotonic()
                process=subprocess.Popen(cmd,stdout=stream,stderr=subprocess.STDOUT,env=os.environ.copy())
                ledger[job]=dict(status="running",pid=process.pid,started_utc=datetime.now(timezone.utc).isoformat(),
                                 command=cmd,log=str(log),attempt=current_attempt,attempts=history,
                                 rerun_reason="attempt 1 JSON serialization failure; writer-only repair")
                try:ledger[job]["start_ticks"]=Path(f"/proc/{process.pid}/stat").read_text().split(") ",1)[1].split()[19]
                except FileNotFoundError:ledger[job]["start_ticks"]=None
                save()
                _,wait_status,usage=os.wait4(process.pid,0)
                rc=os.waitstatus_to_exitcode(wait_status)
                process.returncode=rc
                history.append(dict(attempt=current_attempt,started_utc=ledger[job]["started_utc"],
                                    ended_utc=datetime.now(timezone.utc).isoformat(),rc=rc,
                                    elapsed_seconds=round(time.monotonic()-attempt_started,6),
                                    peak_rss_kib=usage.ru_maxrss,pid=process.pid,
                                    start_ticks=ledger[job]["start_ticks"],command=cmd))
            if rc==0:
                obj=json.loads(out.read_text());validate_session(obj)
                ledger[job]=dict(status=obj["status"],path=str(out),sha256=sha(out),log=str(log),
                                 attempt=current_attempt,attempts=history,
                                 elapsed_seconds=history[-1]["elapsed_seconds"],
                                 peak_rss_kib=history[-1]["peak_rss_kib"])
                if obj["status"]=="structural_exclusion":
                    z=obj["structure"]
                    ledger[job].update(k=z["k"],reason_codes=(
                        (["k_below_4"] if z["k"]<4 else [])+
                        (["usable_class_total_below_20"] if min(z["totals"])<20 else [])))
                break
            # This dispatch allows one new attempt per object; record errors and continue.
            message=log.read_text()
            retry=rc<0 or any(term in message for term in ("OSError:","FileNotFoundError:","PermissionError:","MemoryError:"))
            first_error=next((line for line in message.splitlines() if line.startswith("Traceback")),None)
            if first_error is None: first_error=next(iter(message.splitlines()),"no child output")
            ledger[job].update(status="failed",rc=rc,retryable=retry,attempts=history,
                               elapsed_seconds=history[-1]["elapsed_seconds"],
                               peak_rss_kib=history[-1]["peak_rss_kib"],
                               error_first_line=first_error)
            if not retry:break
        ledger[job]["rerun_reason"]="attempt 1 failed at JSON serialization; writer-only fix"
        ledger[job]["prior_ledger"]=str(previous_ledger)
        save()
        print("Object engineering status:",job,ledger[job]["status"],"attempt",ledger[job]["attempt"],flush=True)
    # Aggregations remain in files; no numerical results are printed.
    for ds,cohort in (("ds003523","dev_prerun"),("ds004117","dev_prerun"),("ds004117","confirm")):
        cmd=[sys.executable,str(home/"rep_aggregate.py"),"--manifest",str(args.manifest),"--dataset",ds,
             "--cohort",cohort,"--input-dir",str(args.output_root/ds),"--output",str(args.output_root/ds/f"aggregate_{cohort}.json")]
        if args.reference_widths:cmd.extend(["--reference-widths",str(args.reference_widths)])
        subprocess.run(cmd,check=True)
        if ds=="ds004117" and cohort=="confirm":
            for drop in (1,4):
                alt=cmd.copy();alt[alt.index("--output")+1]=str(args.output_root/ds/f"aggregate_confirm.drop-run-{drop}.json")
                subprocess.run(alt+["--drop-run",str(drop)],check=True)
    controller.update(status="DONE",ended_utc=datetime.now(timezone.utc).isoformat(),
                      failed_objects=sum(v["status"]=="failed" for v in ledger.values()))
    write_json(controller_path,controller)
    save("DONE")
    print("Stage 2 controller stopped; inspect engineering ledger and update PROGRESS.md after review")


if __name__=="__main__":main()
