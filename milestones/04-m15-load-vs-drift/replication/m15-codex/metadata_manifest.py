"""Create a frozen-cohort/session manifest by reading text metadata only."""
import argparse
from pathlib import Path
import json
from rep_session import (PREREG_HASH,LIST_HASH,sha,rows,discover,parse_events,channel_names,
                         require,write_json)


def build(prereg_root,data_parent):
    prereg_root=Path(prereg_root);data_parent=Path(data_parent)
    require(sha(prereg_root/"PREREGISTRATION.md")==PREREG_HASH,"registration hash mismatch")
    require(sha(prereg_root/"SUBJECT_LISTS.json")==LIST_HASH,"subject list hash mismatch")
    lists=json.loads((prereg_root/"SUBJECT_LISTS.json").read_text())
    out=dict(prereg_sha256=PREREG_HASH,subject_lists_sha256=LIST_HASH,original_ids={},groups={},metadata=[])
    for ds in ("ds003523","ds004117"):
        out[ds]={"confirm":{},"dev_prerun":{}}
        require(not set(lists[ds]["confirm"])&set(lists[ds]["dev"]),"cohort overlap")
        for sub in lists[ds]["confirm"]:
            out[ds]["confirm"][sub]=["ses-01","ses-02","ses-03"] if ds=="ds003523" else ["ses-01"]
        for sub in lists[ds]["dev_prerun"]:
            ss=sorted(p.name for p in (data_parent/ds/sub).glob("ses-*") if any((p/"eeg").glob("*events.tsv")))
            require(bool(ss),"development metadata missing: "+ds+"/"+sub)
            out[ds]["dev_prerun"][sub]=ss
        targets=dict(out[ds]["dev_prerun"])
        if ds=="ds004117":targets.update(out[ds]["confirm"])
        for sub,sessions in targets.items():
            for ses in sessions:
                paths=discover(data_parent/ds,ds,sub,ses)
                for run,event_path in paths.items():
                    trials=parse_events(event_path,ds,run)
                    cp=Path(str(event_path).replace("events.tsv","channels.tsv"))
                    names=channel_names(cp,ds)
                    out["metadata"].append(dict(dataset=ds,subject=sub,session=ses,run=run,
                                                events=str(event_path),events_sha256=sha(event_path),
                                                channels=str(cp),channels_sha256=sha(cp),
                                                n_trials=len(trials),n_channels=len(names)))
    participants=prereg_root/"admission/cache/ds003523__participants.tsv"
    if not participants.is_file():participants=data_parent/"ds003523/participants.tsv"
    if participants.is_file():
        for row in rows(participants):
            sub=row["participant_id"]
            out["original_ids"][sub]=row.get("Original_ID")
            out["groups"][sub]=row.get("Group")
        out["participants_metadata"]=dict(path=str(participants),sha256=sha(participants))
    else:out["participants_metadata"]="unavailable; clinical grouping not evaluated"
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prereg-root",type=Path,required=True)
    p.add_argument("--data-parent",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    out=build(args.prereg_root,args.data_parent)
    write_json(args.output,out)
    print("PASS: frozen cohort and event/channel metadata inventory; no EEG opened")


if __name__=="__main__":main()
