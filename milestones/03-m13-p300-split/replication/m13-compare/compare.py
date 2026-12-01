"""Compare M13 JSON only; deliberately imports neither implementation nor EEG libraries."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import statistics

for _name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_name] = '1'

ROOT = Path(__file__).resolve().parent
COUNTS = {'BNCI2014_008': (8, 120), 'BNCI2014_009': (10, 96),
          'BI2013a': (24, 96), 'BNCI2015_003': (10, 540),
          'Huebner2017': (13, 68), 'Lee2019_ERP': (54, 60)}
PIPES = ('P1', 'P2')
MISSING = '<MISSING>'
EXPECTED = {
    'P2': 'P2: formal integer slicing vs independent resample_poly anti-alias resampling',
    'P1': 'P1: formal LogisticRegression max_iter=1000 vs independent library default',
    'C': 'C/C3: declared RNG/tail assignment conventions may differ',
    'Rm': 'Rm: declared sampling/consumption order may differ',
    'within': 'within: formal all seed cells pooled vs independent seed-equal means',
    'null': 'null: different label RNG algorithm/seeding/redraw limits',
}
PREREG_HASH = 'ed0ed0aec0be3f5bfd1e936ab4806ae442b1ba085ef6096d338595e5771df542'
REP_HASH = 'f898e854923efd72e88a1461b14af1d1ffd7709aba7b631ae5d5b7095f2aaec4'
VERSIONS = {'mne': '1.13.2', 'moabb': '1.7.2', 'sklearn': '1.9.1', 'pyriemann': '0.12'}


def arms(ds):
    return ('R', 'C', 'RG', 'Rm') + (('R3', 'C3') if ds == 'BNCI2014_009' else ())


def finite(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def avg(v):
    v = [x for x in v if finite(x)]
    return statistics.mean(v) if v else None


def subtract(a, b):
    return a - b if finite(a) and finite(b) else None


def structure_equal(a, b):
    if finite(a) and finite(b):
        return math.isclose(a, b, rel_tol=0., abs_tol=1e-9)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(structure_equal(a[k], b[k]) for k in a)
    return a == b


def get(obj, *keys):
    for k in keys:
        if not isinstance(obj, dict) or k not in obj:
            return MISSING
        obj = obj[k]
    return obj


class Invalid(ValueError):
    pass


def need(obj, *keys):
    v = get(obj, *keys)
    if v == MISSING:
        raise Invalid('missing field ' + '/'.join(map(str, keys)))
    return v


def scan_finite(obj, path=''):
    if isinstance(obj, float) and not math.isfinite(obj):
        raise Invalid('nonfinite value at ' + path)
    if isinstance(obj, dict):
        for k, v in obj.items():
            scan_finite(v, path + '/' + str(k))
    if isinstance(obj, list):
        for k, v in enumerate(obj):
            scan_finite(v, path + '/' + str(k))


def number(obj, *keys, optional=False):
    v = need(obj, *keys)
    if v is None and optional:
        return v
    if not finite(v):
        raise Invalid('invalid numeric field ' + '/'.join(keys))
    return v


def normalize_formal(obj, ds, sub, kind):
    scan_finite(obj)
    if (need(obj, 'dataset'), need(obj, 'subject')) != (ds, sub):
        raise Invalid('filename/content identity mismatch')
    if need(obj, 'engineering') is not False or need(obj, 'null') is not (kind == 'null'):
        raise Invalid('engineering/null mode mismatch')
    if need(obj, 'seeds') != list(range(5)):
        raise Invalid('expected seeds 0..4')
    if need(obj, 'versions') != VERSIONS:
        raise Invalid('formal version mismatch')
    sf, win = number(obj, 'sfreq'), number(obj, 'win_s')
    source = need(obj, 'sessions')
    if not isinstance(source, dict) or not source:
        raise Invalid('empty/invalid sessions')
    sessions = {}
    for sid, s in source.items():
        runs = need(s, 'runs')
        excluded = sorted(need(s, 'excluded_runs'))
        checks = {r: {'n_chars': number(c, 'n_chars'),
                      'threshold': number(c, 'boundary_thr_s'),
                      'min_gap': number(c, 'min_boundary_gap_s', optional=True),
                      'gap_ge_win': need(c, 'boundary_gap_ge_win')} for r, c in runs.items()}
        row = {'excluded': 'excluded' in s, 'excluded_runs': excluded, 'runs': checks,
               'n_chars': number(s, 'n_chars'), 'sfreq': sf, 'window_s': win}
        row['n_epochs'] = number(s, 'n') if not row['excluded'] else row['n_chars'] * COUNTS[ds][1]
        row['values'], row['train'] = {}, {}
        if not row['excluded']:
            for p in PIPES:
                for a in (('R', 'C') if kind == 'null' else arms(ds)):
                    rows = [need(s, f'null{i}', f'{p}/{a}') for i in range(5)] if kind == 'null' else [need(s, f'{p}/{a}')]
                    for r in rows:
                        for flag in ('flags_any_nonfinite', 'flags_any_constant_scores'):
                            if need(r, flag):
                                raise Invalid(f'{sid}/{p}/{a}: bad score flag {flag}')
                        if r.get('auc') is None and (a not in ('RG', 'Rm') or not r.get('n_skipped_small_train')):
                            raise Invalid(f'{sid}/{p}/{a}: unexplained null AUC')
                    row['values'][f'{p}/auc/{a}'] = avg(number(r, 'auc', optional=a in ('RG', 'Rm')) for r in rows)
                    if kind == 'main':
                        row['values'][f'{p}/within/{a}'] = number(rows[0], 'auc_within_char', optional=a in ('RG', 'Rm'))
                    row['train'][f'{p}/{a}'] = avg(number(r, 'train_size_mean') for r in rows)
        sessions[str(sid)] = row
    return sessions


def normalize_rep(obj, ds, sub):
    scan_finite(obj)
    if (need(obj, 'dataset'), need(obj, 'subject')) != (ds, sub):
        raise Invalid('filename/content identity mismatch')
    if need(obj, 'schema') != 'm13-independent-v1' or need(obj, 'mode') != 'confirmation':
        raise Invalid('schema/mode mismatch')
    if need(obj, 'cv_seeds') != list(range(5)) or need(obj, 'status') not in ('ok', 'excluded') or need(obj, 'flags'):
        raise Invalid('seed/status/flags error')
    if need(obj, 'prereg_sha256') != PREREG_HASH or need(obj, 'implementation_sha256') != REP_HASH:
        raise Invalid('independent frozen identity mismatch')
    versions = need(obj, 'versions')
    if any(versions.get('scikit-learn' if k == 'sklearn' else k) != v for k, v in VERSIONS.items()):
        raise Invalid('independent version mismatch')
    source = need(obj, 'sessions')
    if not isinstance(source, list) or not source:
        raise Invalid('empty/invalid sessions')
    main, null = {}, {}
    for s in source:
        sid = str(need(s, 'session'))
        if sid in main:
            raise Invalid('duplicate session ' + sid)
        if need(s, 'status') not in ('ok', 'excluded'):
            raise Invalid('invalid session status')
        reports = need(s, 'run_checks')
        runs = {str(need(c, 'run')): c for c in reports}
        if len(runs) != len(reports):
            raise Invalid('duplicate run')
        checks = {r: {'n_chars': number(c, 'n_trials'), 'threshold': number(c, 'threshold_s'),
                      'min_gap': number(c, 'min_boundary_s', optional=True),
                      'gap_ge_win': need(c, 'gap_ge_win')} for r, c in runs.items()}
        excluded = sorted(r for r, c in runs.items() if need(c, 'status') == 'excluded')
        row = {'excluded': s['status'] == 'excluded', 'excluded_runs': excluded, 'runs': checks,
               'n_chars': sum(c['n_chars'] for r, c in checks.items() if r not in excluded),
               'n_epochs': sum(number(c, 'n_epochs') for r, c in runs.items() if r not in excluded),
               'sfreq': number(s, 'sfreq'), 'window_s': number(s, 'window_s')}
        main[sid] = {**row, 'values': {}, 'train': {}}
        null[sid] = {**row, 'values': {}, 'train': {}}
        if row['excluded']:
            continue
        for p in PIPES:
            for a in arms(ds):
                result = need(s, 'analysis', 'results', p)
                for out, key in (('auc', 'auc'), ('within', 'within_auc')):
                    main[sid]['values'][f'{p}/{out}/{a}'] = number(result, key, a, optional=a in ('RG', 'Rm'))
                main[sid]['train'][f'{p}/{a}'] = number(result, 'mean_n_train', a)
                if result['auc'][a] is None:
                    seeds = need(s, 'analysis', 'seeds', p)
                    if a not in ('RG', 'Rm') or not any(
                            f.get('skip') == 'train_class_lt_10'
                            for v in seeds.values() for f in need(v, a, 'folds')):
                        raise Invalid('unexplained independent null AUC')
            for a in ('R', 'C'):
                null[sid]['values'][f'{p}/auc/{a}'] = number(s, 'null', 'results', p, a)
                details = need(s, 'null', 'repetitions_detail', p)
                if len(details) != 5:
                    raise Invalid('null repetitions must be five')
                null[sid]['train'][f'{p}/{a}'] = avg(number(r, a, 'mean_n_train') for r in details)
    if need(obj, 'null', 'session_status') != {sid: 'excluded' if s['excluded'] else 'ok' for sid, s in main.items()}:
        raise Invalid('independent main/null session status mismatch')
    if need(obj, 'null', 'repetitions') != list(range(5)):
        raise Invalid('null repetition identities mismatch')
    return main, null


def subject_values(sessions, kind, ds):
    kept = [s['values'] for s in sessions.values() if not s['excluded']]
    out = {}
    for p in PIPES:
        for a in (('R', 'C') if kind == 'null' else arms(ds)):
            out[f'{p}/{kind}/auc/{a}'] = avg(s[f'{p}/auc/{a}'] for s in kept)
        for name, ra, ca, metric in [('R_minus_C', 'R', 'C', 'auc')] + ([] if kind == 'null' else [
                ('within_R_minus_C', 'R', 'C', 'within'), ('Rm_minus_RG', 'Rm', 'RG', 'auc')]
                + ([('R3_minus_C3', 'R3', 'C3', 'auc')] if ds == 'BNCI2014_009' else [])):
            out[f'{p}/{kind}/{name}'] = avg(subtract(s[f'{p}/{metric}/{ra}'], s[f'{p}/{metric}/{ca}']) for s in kept)
    return out


def reasons(metric):
    p, kind, *rest = metric.split('/')
    out = [EXPECTED[p]]  # Potential numerical differences, never a finding of correctness.
    if kind == 'null':
        out.append(EXPECTED['null'])
    if any(x in metric for x in ('/C', 'R_minus_C', 'R3_minus_C3')):
        out.append(EXPECTED['C'])
    if 'Rm' in metric:
        out.append(EXPECTED['Rm'])
    if 'within' in metric:
        out.append(EXPECTED['within'])
    return out


def compare_records(formal, independent, expected, thresholds=(1e-6, .01)):
    """Mappings keyed (dataset, subject, kind) / (dataset, subject); no file IO."""
    report = {'schema': 'm13-compare-v1', 'thresholds': list(thresholds), 'missing': [],
              'unexpected': [], 'expected_possible': [], 'not_recorded': [], 'subjects': [], 'distributions': {}}
    samples = {}
    def issue(bucket, ident, field, left, right, **extra):
        report[bucket].append({'dataset': ident[0], 'subject': ident[1], 'field': field,
                               'formal': left, 'independent': right, **extra})
    wanted = set(expected) | {(d, s) for d, s, _ in formal} | set(independent)
    if not wanted:
        report['unexpected'].append({'field': 'empty_inventory', 'error': 'no subjects requested or supplied'})
    for ds, sub in sorted(wanted):
        ident = ds, sub
        absent = [kind for kind in ('main', 'null') if (ds, sub, kind) not in formal]
        if ident not in independent:
            absent.append('independent')
        if absent:
            report['missing'].append({'dataset': ds, 'subject': sub, 'absent': absent})
            continue
        try:
            fm = normalize_formal(formal[ds, sub, 'main'], ds, sub, 'main')
            fn = normalize_formal(formal[ds, sub, 'null'], ds, sub, 'null')
            rm, rn = normalize_rep(independent[ident], ds, sub)
            for label, a, b in [('formal main/null', fm, fn), ('main', fm, rm), ('null', fn, rn)]:
                if set(a) != set(b):
                    issue('unexpected', ident, label + '/session_set', sorted(a), sorted(b))
                for sid in sorted(set(a) & set(b)):
                    for key in ('excluded', 'excluded_runs', 'runs', 'n_chars', 'n_epochs', 'sfreq', 'window_s'):
                        if not structure_equal(a[sid][key], b[sid][key]):
                            issue('unexpected', ident, f'{label}/{sid}/{key}', a[sid][key], b[sid][key])
                    if label != 'formal main/null':
                        for key in sorted(set(a[sid]['train']) | set(b[sid]['train'])):
                            av, bv = a[sid]['train'].get(key, MISSING), b[sid]['train'].get(key, MISSING)
                            if not structure_equal(av, bv):
                                possible = label == 'null' or key.endswith(('/C', '/C3', '/Rm'))
                                issue('expected_possible' if possible else 'unexpected', ident,
                                      f'{label}/{sid}/train_mean/{key}', av, bv,
                                      reason='RNG convention' if possible else 'training count mismatch')
            report['not_recorded'].append({'dataset': ds, 'subject': sub,
                'field': 'individual fold train counts', 'reason': 'formal records mean across folds/seeds only; compared mean, cannot compare individual folds'})
            fv = {**subject_values(fm, 'main', ds), **subject_values(fn, 'null', ds)}
            rv = {**subject_values(rm, 'main', ds), **subject_values(rn, 'null', ds)}
            # Independently check stored replication subject summaries against its sessions.
            obj = independent[ident]
            for sid, s in rm.items():
                if s['excluded']:
                    continue
                original = next(x for x in obj['sessions'] if str(x['session']) == sid)
                for kind, sessions in [('main', {sid: s}), ('null', {sid: rn[sid]})]:
                    for key, val in subject_values(sessions, kind, ds).items():
                        p, _, *tail = key.split('/')
                        if tail[0] == 'auc':
                            continue
                        path = ('analysis', 'results', p, 'delta', tail[0]) if kind == 'main' else ('null', 'results', p, 'delta')
                        stored = need(original, *path)
                        if stored != val and not (finite(stored) and finite(val) and abs(stored-val) <= 1e-12):
                            issue('unexpected', ident, f'{sid}/{key}/rep_delta_vs_arms', val, stored)
            for key, val in rv.items():
                p, kind, *tail = key.split('/')
                path = ('subject_results', p, 'auc', tail[1]) if tail[0] == 'auc' else ('subject_results', p, 'delta', tail[0])
                if kind == 'null':
                    path = ('null', 'subject_results', p, tail[1] if tail[0] == 'auc' else 'delta')
                stored = need(obj, *path)
                if stored != val and not (finite(stored) and finite(val) and abs(stored-val) <= 1e-12):
                    issue('unexpected', ident, key + '/rep_summary_vs_sessions', val, stored)
            entries = {}
            for key in fv:
                av, bv = fv[key], rv[key]
                diff = abs(av-bv) if finite(av) and finite(bv) else None
                entries[key] = {'formal': av, 'independent': bv, 'abs_diff': diff, 'possible_reasons': reasons(key)}
                if diff is not None:
                    samples.setdefault(key, []).append({'dataset': ds, 'subject': sub, 'abs_diff': diff})
                    if diff > min(thresholds):
                        issue('expected_possible', ident, key, av, bv, abs_diff=diff, reasons=reasons(key))
                elif av != bv:
                    issue('unexpected', ident, key + '/availability', av, bv)
            report['subjects'].append({'dataset': ds, 'subject': sub, 'metrics': entries,
                'structure': {label: {sid: {k: v for k, v in s.items() if k != 'values'}
                                      for sid, s in sessions.items()}
                              for label, sessions in [('formal_main', fm), ('formal_null', fn),
                                                      ('independent_main', rm), ('independent_null', rn)]}})
        except (Invalid, KeyError, TypeError, ValueError, AttributeError) as exc:
            issue('unexpected', ident, 'invalid_schema', None, None, error=str(exc))
    for metric, rows in sorted(samples.items()):
        def dist(items):
            largest = max(r['abs_diff'] for r in items)
            return {'n': len(items), 'median': statistics.median(r['abs_diff'] for r in items),
                    'max': largest, 'max_at': [r for r in items if r['abs_diff'] == largest],
                    'exceeds': {str(t): [r for r in items if r['abs_diff'] > t] for t in thresholds}}
        report['distributions'][metric] = {'all': dist(rows), 'per_dataset': {
            ds: dist([r for r in rows if r['dataset'] == ds]) for ds in sorted({r['dataset'] for r in rows})}}
    report['status'] = 'unexpected_discrepancies' if report['missing'] or report['unexpected'] else (
        'review_expected_differences' if report['expected_possible'] else 'consistent')
    return report


def markdown(report):
    lines = ['# M13 逐被试对数', '', f"状态：`{report['status']}`。阈值为严格大于；1e-6 是容差一致，不是逐位相等。",
             '', '预期可能不一致仅表示有已声明的候选解释，不能据此放行或认定实现正确。', '',
             '## 结构', '', '字符数、试次数、采样率、窗口、run 诊断和平均训练量均核对；结构标量容差 1e-9。逐会话明细及两侧值在 JSON 的 subjects[].structure 中。', '',
             '| 被试 | 来源 | 会话 | 会话排除 | run 排除 | 字符/试次数 | 闪烁数 | Hz | 窗口秒 |',
             '|---|---|---|---|---|---:|---:|---:|---:|']
    for sub in report['subjects']:
        for label, sessions in sub['structure'].items():
            for sid, s in sessions.items():
                lines.append(f"| {sub['dataset']}/{sub['subject']} | {label} | {sid} | {s['excluded']} | {s['excluded_runs']} | {s['n_chars']} | {s['n_epochs']} | {s['sfreq']} | {s['window_s']} |")
    lines += ['', '## 数值绝对差分布', '',
             '| 指标 | 范围 | n | 绝对差中位数 | 最大值 | 最大值被试 | 超阈值人数 |',
             '|---|---|---:|---:|---:|---|---|']
    for key, groups in report['distributions'].items():
        for scope, d in [('all', groups['all']), *groups['per_dataset'].items()]:
            loc = ', '.join(f"{r['dataset']}/{r['subject']}" for r in d['max_at'])
            lines.append(f"| {key} | {scope} | {d['n']} | {d['median']:.9g} | {d['max']:.9g} | {loc} | " +
                         ', '.join(f'{t}: {len(v)}' for t, v in d['exceeds'].items()) + ' |')
    for key, title in [('missing', '缺失'), ('unexpected', '意外不一致'),
                       ('expected_possible', '预期可能不一致'), ('not_recorded', '未记录 / 无法比较')]:
        lines += ['', '## ' + title, '']
        lines += ['- `' + json.dumps(r, ensure_ascii=False, allow_nan=False) + '`' for r in report[key]] or ['无。']
    lines += ['', '## 超阈值被试清单', '']
    for key, groups in report['distributions'].items():
        for t, rows in groups['all']['exceeds'].items():
            lines.append(f'- {key} > {t}: ' + (', '.join(f"{r['dataset']}/{r['subject']} ({r['abs_diff']:.9g})" for r in rows) or '无'))
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('formal', type=Path)
    parser.add_argument('independent', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'output')
    parser.add_argument('--datasets', nargs='+', choices=sorted(COUNTS), default=sorted(COUNTS))
    parser.add_argument('--thresholds', nargs='+', type=float, default=[1e-6, .01])
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(ROOT):
        parser.error('output must be under ' + str(ROOT))
    if not all(finite(t) and t >= 0 for t in args.thresholds):
        parser.error('thresholds must be finite and nonnegative')
    formal, independent, provenance, errors = {}, {}, [], []
    # Exact expected filenames only: no recursive scan, aggregate/smoke JSON never loaded.
    expected = [(ds, s) for ds in args.datasets for s in range(2, COUNTS[ds][0]+1)]
    for ds, sub in expected:
        files = [(args.formal / ds / f'{sub}-{kind}.json', formal, (ds, sub, kind)) for kind in ('main', 'null')]
        files.append((args.independent / ds / f'{sub}.json', independent, (ds, sub)))
        for path, target, key in files:
            if not path.exists():
                continue
            try:
                raw = path.read_bytes()
                target[key] = json.loads(raw)
                provenance.append({'path': str(path.resolve()), 'sha256': hashlib.sha256(raw).hexdigest()})
            except (OSError, ValueError) as exc:
                errors.append({'path': str(path), 'error': str(exc)})
    report = compare_records(formal, independent, expected, args.thresholds)
    report.update(inputs=provenance, input_errors=errors, datasets=args.datasets,
                  scope='all confirmation subjects in selected datasets', possible_conventions=EXPECTED)
    if errors:
        report['status'] = 'unexpected_discrepancies'
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'compare.json').write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    (args.output / 'compare.md').write_text(markdown(report) + '\n输入错误：' + json.dumps(errors, ensure_ascii=False)+'\n')
    print(report['status'])
    return 2 if report['status'] == 'unexpected_discrepancies' else (1 if report['status'] == 'review_expected_differences' else 0)


if __name__ == '__main__':
    raise SystemExit(main())
