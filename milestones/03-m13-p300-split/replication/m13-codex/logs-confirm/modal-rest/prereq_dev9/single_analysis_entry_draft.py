#!/usr/bin/env python3
"""REVIEW-ONLY DRAFT: import has no Modal import, App/Volume creation or RPC.

After independent approval, the existing driver may explicitly call
register_after_approval with an already approved App, dedicated Volume, image,
and unchanged analysis callable. Do not point modal run at this file.
"""
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

def utc_filename_time():
    return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')

def safe_component(value):
    text=str(value)
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,120}',text):
        raise ValueError('unsafe marker filename component')
    return text

def exclusive_committed_marker(directory, volume, identity, phase, **extra):
    """No append to shared files. x mode + UUID names; not a distributed lock."""
    folder=Path(directory); folder.mkdir(parents=True,exist_ok=True)
    allowed={'state','error_type'}
    if set(extra)-allowed: raise ValueError('only metadata is allowed in ledger')
    data={**identity,'phase':phase,'marker_utc':utc_filename_time(),**extra}
    filename='__'.join(safe_component(data[k]) for k in
        ('dataset','subject','call_id','container_id','started_utc','attempt_uuid'))+'__'+safe_component(phase)+'.json'
    path=folder/filename
    # This prevents overwrite in this container's mounted view. Unique names
    # avoid expected cross-container collisions; Volume is not WORM storage.
    with path.open('x',encoding='utf-8') as stream:
        json.dump(data,stream,sort_keys=True); stream.write('\n'); stream.flush();os.fsync(stream.fileno())
    # No analysis may run until this explicit persistence operation succeeds.
    volume.commit()
    return path

def register_after_approval(*, app, marker_volume, image, ledger_mount,
                            analysis_callable, mne_data, baseline_path,
                            trusted_baseline_sha256, other_volumes=None,
                            timeout_seconds=7200):
    """Registration DRAFT, never called in this task. No creation or lookup.

    analysis_callable(dataset, subject) must use the frozen implementation,
    perform exactly one analysis, write only its opaque result artifact, and
    neither retry nor print scores. Its stdout behavior requires separate review.
    Download/extraction must already have finished before entering this function.
    """
    import modal
    from verify_huebner_inputs_draft import verify_huebner_inputs
    volumes=dict(other_volumes or {})
    if ledger_mount in volumes: raise ValueError('ledger mount collision')
    volumes[ledger_mount]=marker_volume

    @app.function(image=image,volumes=volumes,retries=0,
                  single_use_containers=True,timeout=timeout_seconds,
                  max_containers=1)
    def analyze_one(dataset,subject,execution_key):
        # First application action is to persist a START, before any data/hash
        # read or analysis. IDs/time/UUID are metadata required to name it.
        identity={'dataset':safe_component(dataset),'subject':safe_component(subject),
                  'call_id':safe_component(modal.current_function_call_id()),
                  'container_id':safe_component(os.environ['MODAL_TASK_ID']),
                  'started_utc':utc_filename_time(),'attempt_uuid':uuid.uuid4().hex,
                  'execution_key':safe_component(execution_key)}
        exclusive_committed_marker(ledger_mount,marker_volume,identity,'start')
        state='gate_failed'; error_type=None
        try:
            if dataset!='Huebner2017' or int(subject) not in {2,3,4,5,6,8}:
                raise ValueError('draft scope is only the six baseline Huebner subjects')
            verify_huebner_inputs(mne_data,baseline_path,trusted_baseline_sha256)
            # A separate marker disambiguates entry/hash failures from analyses.
            exclusive_committed_marker(ledger_mount,marker_volume,identity,'analysis_entered')
            state='analysis_failed'
            # Exactly ONE call: no attempt_start, retry loop, catch-and-repeat,
            # map, spawn, automatic driver retry, or result comparison.
            analysis_callable(dataset,int(subject))
            state='completed'
        except Exception as exc:
            error_type=type(exc).__name__
            # Never propagate a result-bearing exception message/traceback.
            raise RuntimeError('single analysis stopped; inspect metadata ledger') from None
        finally:
            extra={'state':state}
            if error_type is not None: extra['error_type']=error_type
            exclusive_committed_marker(ledger_mount,marker_volume,identity,'end',**extra)
        return {'status':'completed','execution_key':execution_key}

    return analyze_one

if __name__=='__main__':
    raise SystemExit('review-only draft; no App, Volume, or analysis is started')
