"""M13 §9b structure-only gate; --formal is the run_formal.sh backend.
No EEG imports on checksum/test/formal startup paths. Smoke runs never seal.
"""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'HF_HUB_OFFLINE'):
    os.environ[_key] = '1'
os.environ['MNE_DATA'] = '<DATA_DIR>/mne_data'
os.environ['MOABB_DOWNLOAD_PROVIDER'] = 'upstream'
os.environ['MNE_DONTWRITE_HOME'] = 'true'
os.environ.setdefault('MPLCONFIGDIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'prerun', '.mplconfig'))
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import gc
import hashlib
import json
from pathlib import Path
import re
import resource
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def utc():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    tmp.replace(path)


def require_count(rows):
    if len(rows) != 108:
        raise ValueError(f'Lee manifest: expected 108 lines, got {len(rows)}')


def require_unique(paths):
    if len(paths) != len(set(paths)):
        raise ValueError('Lee manifest: duplicate paths')


def require_hash(path, expected):
    if sha(path) != expected:
        raise ValueError(f'sha256 mismatch: {path}')


def check_lee(path):
    rows = Path(path).read_text().splitlines()
    require_count(rows)
    entries = []
    for i, row in enumerate(rows, 1):
        m = re.fullmatch(r'([0-9a-fA-F]{64}) [ *](.+)', row)
        if not m:
            raise ValueError(f'Lee manifest malformed line {i}')
        p = Path(m[2])
        if not p.is_absolute():
            p = Path(path).parent / p
        entries.append((p.resolve(), m[1].lower()))
    require_unique([str(p) for p, _ in entries])
    errors = []
    for p, h in entries:
        try:
            require_hash(p, h)
        except (OSError, ValueError) as exc:
            errors.append(str(exc))
    if errors:
        raise ValueError('Lee verification failed: ' + '; '.join(errors))
    return {'status': 'passed', 'files': len(entries)}


def require_frozen(root):
    if not (root / 'FROZEN.json').is_file():
        raise ValueError('FROZEN.json missing')


def require_loads(failures, missing):
    unlisted = [f for f in failures if str(f['subject']) not in missing.get(f['dataset'], {})]
    if unlisted:
        raise ValueError(f'unlisted load_failures: {unlisted}')


def require_declared_failed(failures, missing):
    # A declared-missing subject must be one that actually failed to load; otherwise it is an exclusion.
    failed = {(f['dataset'], str(f['subject'])) for f in failures}
    extra = [(ds, s) for ds, subs in missing.items() for s in subs if (ds, str(s)) not in failed]
    if extra:
        raise ValueError(f'declared missing but loaded fine (or never attempted): {extra}')


def seal(root, lee_ok, failures, missing):
    target = root / 'prerun/PRERUN.json'
    target.unlink(missing_ok=True)
    if not lee_ok:
        raise ValueError('Lee verification did not pass')
    require_loads(failures, missing)
    require_declared_failed(failures, missing)
    require_frozen(root)
    files = ['lee2019_erp.sha256', 'prerun/inputs_manifest.json',
             'prerun/structure_full.json', 'FROZEN.json', 'prerun_gate.py',
             'run_formal.sh', 'run_prerun_gate.sh']
    # Always sealed (possibly {}): formal skips these subjects, aggregate --missing reads this file.
    write_json(root / 'prerun/missing.json', missing)
    files.append('prerun/missing.json')
    write_json(target, {'written_utc': utc(), 'sha256': {f: sha(root / f) for f in files}})


@contextmanager
def offline():
    # HF_HUB_OFFLINE alone does not disable MOABB/pooch downloads.
    from unittest.mock import patch
    def denied(*args, **kwargs):
        raise OSError('network disabled: required local input missing; no download allowed')
    with patch.object(socket.socket, 'connect', denied), patch.object(socket.socket, 'connect_ex', denied):
        yield


def flatten_paths(obj):
    if isinstance(obj, (str, Path)):
        yield Path(obj).resolve()
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from flatten_paths(v)
    else:
        for v in obj:
            yield from flatten_paths(v)


def input_paths(audit, name, subj):
    ds = getattr(audit.D, name)(**audit.DS_KW.get(name, {}))
    paths = set(flatten_paths(ds.data_path(subj)))
    if not paths:
        raise FileNotFoundError('data_path returned no input files')
    # BrainVision header and marker reference binary/marker companion inputs.
    for p in list(paths):
        if p.suffix.lower() == '.vhdr':
            for field in ('DataFile', 'MarkerFile'):
                m = re.search(r'^' + field + r'=(.+)$', p.read_text(errors='replace'), re.M)
                if not m:
                    raise ValueError(f'{p}: missing {field}')
                paths.add((p.parent / m[1].strip().replace('\\', '/')).resolve())
    # BI2013a uses this metadata to select training and nonadaptive runs.
    if name == 'BI2013a':
        for p in list(paths):
            for parent in p.parents:
                if (parent / 'meta.yml').is_file():
                    paths.add(parent / 'meta.yml')
                    break
    return sorted(paths)


def inspect_load(audit, epochs, labels, meta, n, n_t, result):
    import numpy as np
    # Copied structure-only steps from audit.py:179–184,187–205.
    y = (np.asarray(labels) == 'Target').astype(int)
    sf = epochs.info['sfreq']
    win = epochs.get_data(copy=False).shape[-1] / sf
    if result.setdefault('sfreq', sf) != sf or not np.isclose(result.setdefault('win_s', win), win):
        raise RuntimeError('sfreq/window differ between loads')
    for sess in sorted(meta.session.unique()):
        runs, excluded, nchar = {}, [], 0
        for run in sorted(meta[meta.session == sess].run.unique(), key=audit.run_key):
            idx = np.asarray(sorted(np.where((meta.session == sess) & (meta.run == run))[0],
                                    key=lambda i: epochs.events[i, 0]))
            t = epochs.events[idx, 0] / sf
            g, chk = audit.char_ids(t, y[idx], n, n_t)
            chk['boundary_gap_ge_win'] = audit.gap_ge_win(chk, win)
            runs[str(run)] = chk
            if not (chk['A_multiple'] and chk['B_boundary_gaps'] and chk['C_target_count']):
                excluded.append(str(run))
                continue
            nchar += len(np.unique(g))
        row = {'runs': runs, 'excluded_runs': excluded, 'n_chars': int(nchar),
               'fewer_than_K': bool(nchar < audit.K)}
        if nchar < audit.K:
            row['excluded'] = 'fewer than K characters after run assertions'
        result['sessions'][str(sess)] = row


def inspect_subject(audit, name, subj):
    # A failed late session invalidates the attempt, never a structural exclusion.
    result = {'sessions': {}}
    paths = input_paths(audit, name, subj)
    files = [{'path': str(p), 'bytes': p.stat().st_size, 'sha256': sha(p)} for p in paths]
    iterator = audit.loads(name, subj, audit.P300())
    try:
        for epochs, labels, meta in iterator:
            inspect_load(audit, epochs, labels, meta, *audit.N_PER_CHAR[name], result)
            del epochs, labels, meta
            gc.collect()
    finally:
        iterator.close()
    if not result['sessions']:
        raise ValueError('no sessions loaded')
    # Detect an input changing during loading.
    for entry in files:
        require_hash(entry['path'], entry['sha256'])
    return result, files


def gate(args):
    import aggregate
    smoke = args.datasets is not None or args.subjects is not None
    if not smoke:
        verify_frozen(ROOT)
    out = ROOT / 'prerun'
    out.mkdir(exist_ok=True)
    # Even a failed rerun must not leave a stale authorization behind.
    (out / 'PRERUN.json').unlink(missing_ok=True)
    names = args.datasets.split(',') if args.datasets else list(aggregate.SUBJECT_LISTS)
    if any(n not in aggregate.SUBJECT_LISTS for n in names):
        raise ValueError('unknown dataset')
    subjects = {int(s) for s in args.subjects.split(',')} if args.subjects else None
    missing = json.loads(Path(args.missing).read_text()) if args.missing else {}
    report = {'smoke': smoke, 'datasets': {}, 'load_failures': [], 'summary': {}}
    manifest = {}
    lee_ok = False
    if smoke:
        report['lee_check'] = {'status': 'skipped: smoke only'}
    else:
        try:
            report['lee_check'] = check_lee(ROOT / 'lee2019_erp.sha256')
            lee_ok = True
            lee_digest = sha(ROOT / 'lee2019_erp.sha256')
        except (ValueError, OSError) as exc:
            report['lee_check'] = {'status': 'failed', 'error': str(exc)}
            write_json(out / 'structure_full.json', report)
            write_json(out / 'inputs_manifest.json', {'files': []})
            raise
    with offline():
        import audit
        for name in names:
            report['datasets'][name] = {}
            for subj in aggregate.SUBJECT_LISTS[name]:
                if aggregate.is_development(name, subj) or (subjects is not None and subj not in subjects):
                    continue
                for attempt in range(1, 4):
                    try:
                        row, files = inspect_subject(audit, name, subj)
                        report['datasets'][name][str(subj)] = row
                        for f in files:
                            manifest[f['path']] = f
                        break
                    except Exception as exc:
                        failure = {'dataset': name, 'subject': subj, 'exception_type': type(exc).__name__,
                                   'message': str(exc), 'attempts': attempt}
                        gc.collect()
                else:
                    report['load_failures'].append(failure)
                print(f'{name} subject={subj} UTC={utc()} RSS_peak_MiB={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.1f}', flush=True)
            sessions = [s for r in report['datasets'][name].values() for s in r['sessions'].values()]
            report['summary'][name] = {'excluded_runs': sum(len(s['excluded_runs']) for s in sessions),
                                       'excluded_sessions': sum(s['fewer_than_K'] for s in sessions)}
    write_json(out / 'structure_full.json', report)
    write_json(out / 'inputs_manifest.json', {'files': sorted(manifest.values(), key=lambda f: f['path'])})
    if smoke:
        require_loads(report['load_failures'], missing)
    else:
        # Revalidate the whole manifest after the last subject, before sealing.
        require_hash(ROOT / 'lee2019_erp.sha256', lee_digest)
        for entry in manifest.values():
            require_hash(entry['path'], entry['sha256'])
        seal(ROOT, lee_ok, report['load_failures'], missing)
    return 0


def verify_frozen(root):
    require_frozen(root)
    frozen = json.loads((root / 'FROZEN.json').read_text())['sha256']
    if not isinstance(frozen, dict) or not frozen:
        raise ValueError('empty/invalid FROZEN sha256 mapping')
    for path, expected in frozen.items():
        require_hash(root / path, expected)


def verify_prerun(root):
    sealed = json.loads((root / 'prerun/PRERUN.json').read_text())['sha256']
    required = {'lee2019_erp.sha256', 'prerun/inputs_manifest.json', 'prerun/structure_full.json',
                'FROZEN.json', 'prerun_gate.py', 'run_formal.sh', 'run_prerun_gate.sh',
                'prerun/missing.json'}
    if not required.issubset(sealed):
        raise ValueError('incomplete PRERUN sha256 mapping')
    for path, expected in sealed.items():
        require_hash(root / path, expected)
    # Manifest identity alone cannot detect changed EEG bytes.
    for entry in json.loads((root / 'prerun/inputs_manifest.json').read_text())['files']:
        if Path(entry['path']).stat().st_size != entry['bytes']:
            raise ValueError(f"input size mismatch: {entry['path']}")
        require_hash(entry['path'], entry['sha256'])


def valid_json(path):
    try:
        json.loads(path.read_text(), parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
        return True
    except (OSError, ValueError):
        return False


def valid_result(path, name, subj, kind):
    # Resume and acceptance use the frozen aggregate.py per-file validator (single source of truth).
    import aggregate
    if not valid_json(path):
        return False
    obj = json.loads(path.read_text())
    if not isinstance(obj, dict):
        return False
    errors = []
    try:
        aggregate.validate_result(obj, name, subj, kind, errors, path.name)
    except Exception:  # malformed nesting (e.g. a list where a dict belongs) → reject, never accept
        return False
    return not errors


def bind_identity(out, identity):
    # A formal/ directory belongs to one PRERUN seal; outputs from another seal are never resumed.
    marker = out / 'RUN_IDENTITY.json'
    if marker.exists():
        if json.loads(marker.read_text()).get('prerun_sha256') != identity:
            raise ValueError('formal/ was started under a different PRERUN.json; move it aside first')
    elif any(out.rglob('*.json')):
        raise ValueError('formal/ has results but no RUN_IDENTITY.json; move it aside first')
    else:
        write_json(marker, {'prerun_sha256': identity, 'started_utc': utc()})


def child_env():
    # Smoke-only knobs (M13_SEEDS etc.) must not reach the formal run.
    env = {k: v for k, v in os.environ.items() if not k.startswith('M13_')}
    env.update(OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', HF_HUB_OFFLINE='1')
    return env


def formal(check_only=False, root=ROOT):
    verify_frozen(root)
    verify_prerun(root)
    identity = sha(root / 'prerun/PRERUN.json')
    if check_only:
        print(f'startup checks: PASS PRERUN.sha256={identity}')
        return 0
    import aggregate
    missing = json.loads((root / 'prerun/missing.json').read_text())
    out = root / 'formal'
    out.mkdir(exist_ok=True)
    bind_identity(out, identity)
    success = failed = skipped = declared = 0
    for name, ids in aggregate.SUBJECT_LISTS.items():
        for subj in ids:
            if aggregate.is_development(name, subj):
                continue
            if aggregate.is_declared_missing(missing, name, subj):
                declared += 1
                print(f'{name} subject={subj} skipped: declared missing in sealed prerun/missing.json', flush=True)
                continue
            for kind in ('main', 'null'):
                target = out / name / f'{subj}-{kind}.json'
                if valid_result(target, name, subj, kind):
                    skipped += 1
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                tmp = target.with_suffix('.json.tmp')
                start = time.monotonic()
                for attempt in range(3):
                    tmp.unlink(missing_ok=True)
                    command = [sys.executable, str(Path(__file__).resolve()), '--formal-child',
                               str(root / 'audit.py'), name, str(subj), str(tmp)]
                    if kind == 'null':
                        command.append('--null')
                    # Disk-backed stderr avoids unbounded RAM; retain diagnostic log.
                    errpath = target.with_suffix('.stderr.log')
                    with errpath.open('w') as err:
                        proc = subprocess.run(command, cwd=root, stderr=err, env=child_env())
                    code = proc.returncode
                    if code == 0 and valid_result(tmp, name, subj, kind):
                        tmp.replace(target)
                        success += 1
                        print(f'{name} subject={subj} kind={kind} UTC={utc()} elapsed_s={time.monotonic()-start:.1f}', flush=True)
                        break
                else:
                    failed += 1
                    summary = ' | '.join(errpath.read_text(errors='replace').splitlines()[-20:])
                    if code == 0:
                        summary += ' | exit 0 but output missing/invalid/mismatched JSON'
                    summary = summary.replace('\t', ' ').replace('\r', ' ')
                    with (out / 'job_errors.tsv').open('a') as errors:
                        errors.write(f'{name}\t{subj}\t{kind}\t{code}\t{summary}\n')
                    tmp.unlink(missing_ok=True)
    # failed > 0 → rc 1: aggregate must not run until formal/job_errors.tsv is resolved.
    print(f'success={success} failed={failed} skipped={skipped} declared_missing={declared} PRERUN.sha256={identity}', flush=True)
    return 1 if failed else 0


def formal_child(argv):
    # Subprocesses do not inherit offline(); disable the network in the child before audit.py runs.
    import runpy
    def denied(*args, **kwargs):
        raise OSError('network disabled in formal run: required local input missing; no download allowed')
    socket.socket.connect = denied
    socket.socket.connect_ex = denied
    audit = Path(argv[0]).resolve()
    sys.argv = [str(audit)] + argv[1:]
    sys.path.insert(0, str(audit.parent))
    runpy.run_path(str(audit), run_name='__main__')
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ['--formal-child']:
        return formal_child(argv[1:])
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--datasets', help='comma-separated; smoke only, never seals')
    p.add_argument('--subjects', help='comma-separated; smoke only, never seals')
    p.add_argument('--missing', help='aggregate --missing format: {dataset: {subject: reason}}')
    p.add_argument('--formal', action='store_true', help=argparse.SUPPRESS)
    p.add_argument('--check-only', action='store_true', help='formal startup checks only')
    args = p.parse_args(argv)
    if args.formal:
        if args.datasets or args.subjects or args.missing:
            p.error('formal mode does not accept smoke/missing options')
        return formal(args.check_only)
    if args.check_only:
        p.error('--check-only requires --formal')
    return gate(args)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print(f'STOP: {type(exc).__name__}: {exc}', file=sys.stderr)
        sys.exit(2)
