"""Phase-1 audit harness: deny real EEG, forbidden implementations and network."""
import json
import os
import runpy
import sys
from pathlib import Path

home=Path(sys.argv[1]).resolve()
work=Path(sys.argv[2]).resolve()
data_parent=Path(sys.argv[3]).resolve()
prereg=Path(sys.argv[4]).resolve()
audit=dict(real_eeg_attempts=[],forbidden_attempts=[],network_attempts=[],metadata_reads=[],outside_write_attempts=[])
suffixes=(".set",".fdt",".vhdr",".vmrk",".eeg",".edf",".bdf",".gdf",".cnt",".fif")


def hook(event,args):
    if event=="open" and isinstance(args[0],(str,bytes,os.PathLike)):
        path=Path(os.fsdecode(args[0])).absolute()
        value=str(path)
        flags=args[2] if isinstance(args[2],int) else 0
        if flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
            if not any(path.is_relative_to(root) for root in (home,work)):
                audit["outside_write_attempts"].append(value);raise PermissionError("phase 1 write boundary")
        forbidden=(str(prereg) in value and (path.suffix in (".py",".pyc") or "/formal/" in value
                   or path.name in ("prerun_report.json","prerun.log","synth_results.json","supp_results.json","wcal_results.json")))
        forbidden=forbidden or ("/replications/" in value and str(home) not in value)
        if forbidden:
            audit["forbidden_attempts"].append(value);raise PermissionError("blind boundary")
        if value.startswith(str(data_parent)):
            if value.lower().endswith(suffixes):
                audit["real_eeg_attempts"].append(value);raise PermissionError("phase 1 real EEG forbidden")
            audit["metadata_reads"].append(value)
    if event in ("socket.connect","socket.getaddrinfo"):
        audit["network_attempts"].append(event);raise PermissionError("phase 1 offline")
    if event in ("os.mkdir","os.remove","os.rmdir","os.rename"):
        count=2 if event=="os.rename" else 1
        for i,arg in enumerate(args[:count]):
            path=Path(os.fsdecode(arg))
            fd=args[i+2] if event=="os.rename" else args[2] if event=="os.mkdir" else args[1]
            if not path.is_absolute() and isinstance(fd,int) and fd>=0:
                path=Path(os.readlink(f"/proc/self/fd/{fd}"))/path
            path=path.absolute()
            if not any(path.is_relative_to(root) for root in (home,work)):
                audit["outside_write_attempts"].append(str(path));raise PermissionError("phase 1 filesystem mutation boundary")


sys.addaudithook(hook)
sys.path.insert(0,str(home))
def run(script,args):
    sys.argv=[str(home/script)]+args
    runpy.run_path(str(home/script),run_name="__main__")


try:
    run("rep_aggregate.py",["--selftest"])
    run("rep_session.py",["--selftest","--selftest-output",str(home/"out/synthetic/session.json")])
    run("metadata_manifest.py",["--prereg-root",str(prereg),"--data-parent",str(data_parent),"--output",str(home/"metadata_manifest.json")])
    import unittest
    from unittest.mock import patch
    import rep_aggregate
    from test_replication import SessionTests
    with (work/"mutation_verification.log").open("w") as stream:
        suite=unittest.TestSuite([SessionTests("test_complete_synthetic_and_corruption")])
        with patch.object(rep_aggregate,"validate_session",lambda obj:None):
            mutated=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    assert not mutated.wasSuccessful(), "disabled validator escaped the negative tests"
    with patch.object(rep_aggregate,"classify",lambda lo,hi:"BROKEN"):
        try:rep_aggregate.selftest()
        except rep_aggregate.IntegrityError:pass
        else:raise AssertionError("broken classification escaped tests")
    print("PASS: deliberately disabled validation and broken classification were detected")
    try:
        run("rep_session.py",["ds004117","sub-001","ses-01",str(data_parent/"ds004117"),str(work/"must-not-exist.json")])
    except SystemExit as exc:
        if exc.code!=2:raise
    else:raise AssertionError("missing real-EEG authorization was accepted")
    assert not (work/"must-not-exist.json").exists()
    assert not audit["real_eeg_attempts"] and not audit["forbidden_attempts"] and not audit["network_attempts"] and not audit["outside_write_attempts"]
    print("PASS: real-EEG interlock rejected an unauthorized session invocation")
    print("PASS: audit found no real EEG, forbidden implementation/result, or network access attempts")
    print("PASS: audit found no writes outside authorized output and temporary directories")
finally:
    audit["metadata_reads"]=sorted(set(audit["metadata_reads"]))
    (work/"phase1_access_audit.json").write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
