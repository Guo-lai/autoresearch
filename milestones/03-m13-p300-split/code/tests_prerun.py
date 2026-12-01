"""No EEG imports/loads; real shell startup tests in isolated fixtures.
Every negative case has a disabled-check mutant; unexpected crashes do not count.
"""
import contextlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch
import prerun_gate as G

ROOT = Path(__file__).resolve().parent


class Fixture:
    def __init__(self, root):
        self.root = Path(root)
        (self.root / 'prerun').mkdir()
        for f in ('prerun_gate.py', 'run_formal.sh', 'run_prerun_gate.sh'):
            shutil.copyfile(ROOT / f, self.root / f)
        self.data = self.root / 'data'
        self.data.mkdir()
        self.lines = []
        for i in range(108):
            p = self.data / str(i)
            p.write_text(str(i))
            self.lines.append(f'{G.sha(p)}  {p}')
        self.lee = self.root / 'lee2019_erp.sha256'
        self.write_lines(self.lines)
        (self.root / 'audit.py').write_text('raise RuntimeError("must never execute")\n')
        G.write_json(self.root / 'FROZEN.json', {'sha256': {'audit.py': G.sha(self.root / 'audit.py')}})
        G.write_json(self.root / 'prerun/structure_full.json', {'load_failures': []})
        G.write_json(self.root / 'prerun/inputs_manifest.json', {'files': [
            {'path': str(self.data / '0'), 'bytes': 1, 'sha256': G.sha(self.data / '0')}]})
        self.seal = self.root / 'prerun/PRERUN.json'

    def write_lines(self, lines):
        self.lee.write_text('\n'.join(lines) + '\n')

    def seal_good(self):
        G.seal(self.root, True, [], {})

    def shell(self):
        return subprocess.run(['bash', str(self.root / 'run_formal.sh'), '--check-only'],
                              capture_output=True, text=True)


def rejects(func):
    try:
        func()
    except (ValueError, OSError):
        return True
    return False


def check(name, f):
    if name == 'count':
        f.write_lines(f.lines[:-1])
        assert rejects(lambda: G.check_lee(f.lee))
    elif name == 'duplicate':
        f.write_lines(f.lines[:-1] + [f.lines[0]])
        assert rejects(lambda: G.check_lee(f.lee))
    elif name == 'lee_hash':
        (f.data / '0').write_text('corrupt')
        assert rejects(lambda: G.check_lee(f.lee))
    elif name == 'unlisted_load':
        failures = [{'dataset': 'BNCI2014_008', 'subject': 2,
                     'exception_type': 'FileNotFoundError', 'message': 'missing'}]
        f.seal_good()  # Must remove stale authorization on failed reseal, too.
        bad = rejects(lambda: G.seal(f.root, True, failures, {}))
        assert bad and not f.seal.exists()
    elif name == 'frozen_missing':
        (f.root / 'FROZEN.json').unlink()
        assert rejects(lambda: G.seal(f.root, True, [], {})) and not f.seal.exists()
    elif name == 'lee_failed':
        assert rejects(lambda: G.seal(f.root, False, [], {})) and not f.seal.exists()
    elif name == 'shell_frozen':
        f.seal_good()
        (f.root / 'audit.py').write_text('# changed\n')
        proc = f.shell()
        assert proc.returncode != 0 and 'sha256 mismatch' in proc.stderr
        assert not (f.root / 'formal').exists()
    elif name == 'shell_prerun':
        f.seal_good()
        f.lee.write_text('changed\n')
        proc = f.shell()
        assert proc.returncode != 0 and 'sha256 mismatch' in proc.stderr
        assert not (f.root / 'formal').exists()
    elif name == 'shell_input':
        f.seal_good()
        (f.data / '0').write_text('x')  # Same size, different bytes.
        proc = f.shell()
        assert proc.returncode != 0 and 'sha256 mismatch' in proc.stderr
    elif name == 'shell_seal_missing':
        proc = f.shell()
        assert proc.returncode != 0
    elif name == 'positive':
        assert G.check_lee(f.lee)['files'] == 108
        G.seal(f.root, True, [{'dataset': 'X', 'subject': 2}], {'X': {'2': 'declared reason'}})
        assert f.seal.exists()
        sealed = json.loads(f.seal.read_text())['sha256']
        assert json.loads((f.root / 'prerun/missing.json').read_text()) == {'X': {'2': 'declared reason'}}
        assert sealed['prerun/missing.json'] == G.sha(f.root / 'prerun/missing.json')
        proc = f.shell()
        assert proc.returncode == 0 and 'startup checks: PASS' in proc.stdout, proc.stderr
        assert not (f.root / 'formal').exists()
    else:
        raise ValueError(name)


CASES = ('count', 'duplicate', 'lee_hash', 'unlisted_load', 'frozen_missing',
         'lee_failed', 'shell_frozen', 'shell_prerun', 'shell_input', 'shell_seal_missing', 'positive')
# For subprocess checks mutate the copied module, never production source.
MUTATIONS = {
    'count_disabled': ('count', 'require_count'),
    'duplicate_disabled': ('duplicate', 'require_unique'),
    'lee_hash_disabled': ('lee_hash', 'require_hash'),
    'load_allowlist_disabled': ('unlisted_load', 'require_loads'),
    'frozen_exists_disabled': ('frozen_missing', 'require_frozen'),
    'lee_gate_disabled': ('lee_failed', None),
    'formal_frozen_disabled': ('shell_frozen', 'verify_frozen'),
    'formal_prerun_disabled': ('shell_prerun', 'verify_prerun'),
    'formal_input_hash_disabled': ('shell_input', 'require_hash'),
    'formal_seal_exists_disabled': ('shell_seal_missing', 'verify_prerun'),
}


@contextlib.contextmanager
def mutation(f, target, shell=False):
    if shell:
        p = f.root / 'prerun_gate.py'
        p.write_text(p.read_text().replace("if __name__ == '__main__':",
                     f"def {target}(*args, **kwargs):\n    pass\n\nif __name__ == '__main__':"))
        if target == 'verify_prerun':
            text = p.read_text()
            text = text.replace("if __name__ == '__main__':", "_original_sha = sha\ndef sha(p):\n    return _original_sha(p) if Path(p).exists() else '0' * 64\n\nif __name__ == '__main__':")
            p.write_text(text)
        yield
    elif target is None:
        # Disable only Lee success requirement, keep remaining seal checks intact.
        original = G.seal
        with patch.object(G, 'seal', lambda root, ok, failures, missing: original(root, True, failures, missing)):
            yield
    elif target == 'require_frozen':
        # The absent FROZEN hash would otherwise crash, masking a missing check.
        original_sha = G.sha
        with patch.object(G, target, lambda *a: None), patch.object(
                G, 'sha', lambda p: '0' * 64 if not Path(p).exists() else original_sha(p)):
            yield
    else:
        with patch.object(G, target, lambda *a: None):
            yield


def run_case(name, target=None, mutate=False):
    with tempfile.TemporaryDirectory(prefix='.prerun-test-', dir=ROOT) as tmp:
        f = Fixture(tmp)
        try:
            with mutation(f, target, name.startswith('shell_')) if mutate else contextlib.nullcontext():
                check(name, f)
        except AssertionError:
            return 'assertion'
        except Exception as exc:
            return f'ERROR {type(exc).__name__}: {exc}'
    return 'pass'


if __name__ == '__main__':
    results = {case: run_case(case) for case in CASES}
    failed = {k: v for k, v in results.items() if v != 'pass'}
    print(f'base: {len(CASES)}/{len(CASES)} PASS' if not failed else f'base: FAIL {failed}')
    ok = not failed
    if '--mutations' in sys.argv:
        for name, (case, target) in MUTATIONS.items():
            result = run_case(case, target, True)
            caught = result == 'assertion'
            print(f'mutation {name}: ' + ('caught' if caught else f'MISSED ({result})'))
            ok &= caught
    sys.exit(0 if ok else 1)
