"""M13 formal driver tests (prerun_gate.formal; written after FROZEN.json, not frozen; see DEVIATIONS.md).
Fake audit.py in a temp root; no EEG, no network. `python3 tests_formal_driver.py --mutations`."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import types
from unittest.mock import patch
import prerun_gate as G

HERE = Path(__file__).resolve().parent
FAKE_AUDIT = '''import json, os, socket, sys
name, subj, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
try:
    socket.create_connection(("127.0.0.1", 9), timeout=1); net = "open"
except OSError as e:
    net = "denied" if "network disabled" in str(e) else "other"
calls = os.path.join(os.path.dirname(os.path.abspath(__file__)), "calls.log")
open(calls, "a").write(f"{name} {subj}\\n")
json.dump({"dataset": name, "subject": subj, "engineering": False, "null": "--null" in sys.argv,
           "seeds": [0, 1, 2, 3, 4], "sessions": {"0": {}}, "env_M13_SEEDS": os.environ.get("M13_SEEDS"), "net": net}, open(out, "w"))
'''
FAKE_AGG = types.SimpleNamespace(
    SUBJECT_LISTS={'X': (1, 2, 3)},
    is_development=lambda ds, s: s == 1,
    is_declared_missing=lambda m, ds, s: str(s) in m.get(ds, {}),
    # Stand-in for the frozen validator: slot fields + nonempty sessions (real one tested in 'real_validator').
    validate_result=lambda o, ds, s, k, errors, label: None if (
        o.get('dataset') == ds and o.get('subject') == s and o.get('null') is (k == 'null')
        and o.get('seeds') == [0, 1, 2, 3, 4] and o.get('sessions')) else errors.append(label))


class Root:
    def __init__(self, missing=None):
        self.root = Path(tempfile.mkdtemp(prefix='.formal-test-', dir=HERE))
        (self.root / 'audit.py').write_text(FAKE_AUDIT)
        (self.root / 'prerun').mkdir()
        (self.root / 'prerun/PRERUN.json').write_text('{"sha256": {}}\n')
        (self.root / 'prerun/missing.json').write_text(json.dumps(missing or {}))

    def out(self, subj, kind='main'):
        return self.root / 'formal' / 'X' / f'{subj}-{kind}.json'

    def calls(self):
        p = self.root / 'calls.log'
        return p.read_text().split('\n')[:-1] if p.exists() else []

    def run(self):
        with patch.object(G, 'verify_frozen', lambda r: None), patch.object(G, 'verify_prerun', lambda r: None), \
                patch.dict(sys.modules, {'aggregate': FAKE_AGG}), contextlib.redirect_stdout(io.StringIO()):
            return G.formal(root=self.root)


def check(name, r):
    if name == 'env_and_network':
        with patch.dict(os.environ, {'M13_SEEDS': '1'}):
            assert r.run() == 0
        res = json.loads(r.out(2).read_text())
        assert res['env_M13_SEEDS'] is None, res
        assert res['net'] == 'denied', res
    elif name == 'declared_missing':
        r.root.joinpath('prerun/missing.json').write_text(json.dumps({'X': {'3': 'load failure'}}))
        assert r.run() == 0
        assert r.out(2).exists() and not r.out(3).exists() and not r.out(3, 'null').exists()
        assert 'X 3' not in r.calls()
    elif name == 'stale_result':
        r.out(2).parent.mkdir(parents=True)
        r.out(2).write_text(json.dumps({'dataset': 'X', 'subject': 2, 'engineering': False, 'null': False, 'seeds': [0]}))
        (r.root / 'formal/RUN_IDENTITY.json').write_text(json.dumps({'prerun_sha256': G.sha(r.root / 'prerun/PRERUN.json')}))
        assert r.run() == 0
        assert json.loads(r.out(2).read_text())['seeds'] == [0, 1, 2, 3, 4]
    elif name == 'resume_valid':
        assert r.run() == 0
        n = len(r.calls())
        assert n == 4, r.calls()
        assert r.run() == 0 and len(r.calls()) == n
    elif name == 'identity':
        (r.root / 'formal').mkdir()
        (r.root / 'formal/RUN_IDENTITY.json').write_text('{"prerun_sha256": "other"}')
        try:
            r.run()
        except ValueError as exc:
            assert 'different PRERUN' in str(exc)
        else:
            raise AssertionError('identity mismatch accepted')
        assert not r.calls()
    elif name == 'unmarked_dir':
        r.out(2).parent.mkdir(parents=True)
        r.out(2).write_text(json.dumps({'dataset': 'X', 'subject': 2, 'engineering': False, 'null': False,
                                        'seeds': [0, 1, 2, 3, 4], 'sessions': {}}))
        try:
            r.run()
        except ValueError as exc:
            assert 'no RUN_IDENTITY' in str(exc)
        else:
            raise AssertionError('unmarked formal/ with results was adopted')
        assert not r.calls()
    elif name == 'non_dict_result':
        r.out(2).parent.mkdir(parents=True)
        r.out(2).write_text('[1, 2]')
        r.out(2, 'null').write_text(json.dumps({'dataset': 'X', 'subject': 2, 'engineering': False, 'null': True,
                                                'seeds': [0, 1, 2, 3, 4]}))  # slot fields only, no sessions
        (r.root / 'formal/RUN_IDENTITY.json').write_text(json.dumps({'prerun_sha256': G.sha(r.root / 'prerun/PRERUN.json')}))
        assert r.run() == 0
        assert 'X 2' in r.calls() and r.calls().count('X 2') == 2
    elif name == 'declared_but_loaded':
        try:
            G.require_declared_failed([{'dataset': 'X', 'subject': 2}], {'X': {'2': 'ok', '3': 'loaded fine'}})
        except ValueError as exc:
            assert "('X', '3')" in str(exc)
        else:
            raise AssertionError('declared-missing subject without a load failure accepted')
        G.require_declared_failed([{'dataset': 'X', 'subject': 2}], {'X': {'2': 'ok'}})
    elif name == 'real_validator':
        # The frozen aggregate.validate_result must reject slot-only and corrupted results.
        import aggregate as A
        good_arm = {'auc': 0.8, 'auc_within_char': 0.7}
        sess = {f'{pn}/{an}': dict(good_arm) for pn in A.PIPELINES for an in ('R', 'C', 'RG', 'Rm')}
        obj = {'dataset': 'BNCI2014_008', 'subject': 2, 'engineering': False, 'null': False,
               'seeds': [0, 1, 2, 3, 4], 'versions': dict(A.VERSIONS), 'sessions': {'0': sess}}
        p = r.root / 'r.json'
        def ok(o):
            p.write_text(json.dumps(o))
            with patch.dict(sys.modules, {'aggregate': A}):
                return G.valid_result(p, 'BNCI2014_008', 2, 'main')
        assert ok(obj)
        assert not ok({**obj, 'sessions': {}})
        assert not ok({**obj, 'sessions': {'0': {k: v for k, v in sess.items() if k != 'P1/R'}}})
        assert not ok({**obj, 'versions': {}})
        assert not ok([obj])
        assert not ok({**obj, 'sessions': {'0': {**sess, 'P1/R': [0.8]}}})
        nul = {**obj, 'null': True, 'sessions': {'0': {f'null{i}': [] for i in range(5)}}}
        p.write_text(json.dumps(nul))
        with patch.dict(sys.modules, {'aggregate': A}):
            assert not G.valid_result(p, 'BNCI2014_008', 2, 'null')
    elif name == 'gate_frozen_hash':
        (r.root / 'locked.py').write_text('changed after freeze')
        G.write_json(r.root / 'FROZEN.json', {'sha256': {'locked.py': '0' * 64}})
        args = types.SimpleNamespace(datasets=None, subjects=None, missing=None)
        with patch.object(G, 'ROOT', r.root), patch.dict(sys.modules, {'aggregate': FAKE_AGG}):
            try:
                G.gate(args)
            except ValueError as exc:
                assert 'sha256 mismatch' in str(exc), exc
            else:
                raise AssertionError('full gate ran with a changed frozen file')
        assert not (r.root / 'prerun/structure_full.json').exists()
    else:
        raise ValueError(name)


CASES = ('env_and_network', 'declared_missing', 'stale_result', 'resume_valid', 'identity', 'gate_frozen_hash', 'unmarked_dir', 'non_dict_result', 'declared_but_loaded', 'real_validator')
MUTATIONS = {
    'env_passthrough': ('env_and_network', 'child_env', lambda: dict(os.environ)),
    'child_bypass': ('env_and_network', None, None),
    'valid_json_only': ('stale_result', 'valid_result', lambda p, *a: G.valid_json(p)),
    'identity_disabled': ('identity', 'bind_identity', lambda out, identity: None),
    'missing_ignored': ('declared_missing', None, None),
    'unmarked_adopted': ('unmarked_dir', 'bind_identity', lambda out, identity: None),
    'slot_fields_only': ('non_dict_result', 'valid_result', lambda p, n, s, k: G.valid_json(p) and isinstance(json.loads(p.read_text()), dict) and json.loads(p.read_text()).get('seeds') == [0, 1, 2, 3, 4]),
    'validator_bypassed': ('real_validator', 'valid_result', lambda p, n, s, k: G.valid_json(p) and isinstance(json.loads(p.read_text()), dict)),
    'declared_unchecked': ('declared_but_loaded', 'require_declared_failed', lambda f, m: None),
    'gate_frozen_unchecked': ('gate_frozen_hash', 'verify_frozen', lambda root: None),
}


def run_case(name, mutation=None):
    r = Root()
    try:
        with contextlib.ExitStack() as stack:
            if mutation:
                _, attr, repl = MUTATIONS[mutation]
                if attr:
                    stack.enter_context(patch.object(G, attr, repl))
                elif mutation == 'child_bypass':  # audit.py run directly, without the child's socket patch
                    real = G.subprocess.run
                    def direct(cmd, **kw):
                        i = cmd.index('--formal-child')
                        return real([cmd[0]] + cmd[i + 1:], **kw)
                    stack.enter_context(patch.object(G.subprocess, 'run', direct))
                elif mutation == 'missing_ignored':
                    stack.enter_context(patch.object(FAKE_AGG, 'is_declared_missing', lambda m, ds, s: False))
            check(name, r)
        return None
    except Exception as exc:  # noqa: BLE001 — any failure is a test failure
        return f'{type(exc).__name__}: {exc}'
    finally:
        shutil.rmtree(r.root, ignore_errors=True)


if __name__ == '__main__':
    fails = {c: e for c in CASES if (e := run_case(c))}
    print(f'base: {len(CASES) - len(fails)}/{len(CASES)} PASS' if not fails else f'base: FAIL {fails}')
    rc = 1 if fails else 0
    if '--mutations' in sys.argv:
        for m, (case, _, _) in MUTATIONS.items():
            caught = run_case(case, m) is not None
            print(f'mutation {m}: ' + ('caught' if caught else 'MISSED'))
            rc |= 0 if caught else 1
    sys.exit(rc)
