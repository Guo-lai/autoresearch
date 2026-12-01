"""Synthetic schemas with deliberately distinct pipeline, arm, session values."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import compare as C

DS = 'BNCI2014_009'


def fixture(sub=2, excluded=False):
    formal = {}
    rep = {'schema': 'm13-independent-v1', 'dataset': DS, 'subject': sub,
           'mode': 'confirmation', 'status': 'ok', 'cv_seeds': list(range(5)), 'flags': [],
           'sessions': [], 'subject_results': {},
           'versions': {'scikit-learn' if k == 'sklearn' else k: v for k, v in C.VERSIONS.items()},
           'prereg_sha256': C.PREREG_HASH, 'implementation_sha256': C.REP_HASH,
           'null': {'repetitions': list(range(5)), 'session_status': {}, 'subject_results': {}}}
    for kind in ('main', 'null'):
        formal[DS, sub, kind] = {'dataset': DS, 'subject': sub, 'engineering': False,
            'null': kind == 'null', 'seeds': list(range(5)), 'versions': C.VERSIONS.copy(), 'sfreq': 256., 'win_s': 1.004, 'sessions': {}}
    for si in range(2):
        sid = str(si)
        ex = excluded and si == 1
        fs = {'runs': {'0': {'A_multiple': True, 'B_boundary_gaps': True, 'C_target_count': True,
              'n_chars': 6, 'boundary_thr_s': 1., 'min_boundary_gap_s': 2., 'boundary_gap_ge_win': True}},
              'excluded_runs': [], 'n_chars': 6, 'n': 576}
        rs = {'session': sid, 'status': 'excluded' if ex else 'ok', 'sfreq': 256., 'window_s': 1.004,
              'run_checks': [{'run': '0', 'status': 'ok', 'n_trials': 6, 'n_epochs': 576,
              'threshold_s': 1., 'min_boundary_s': 2., 'gap_ge_win': True}],
              'analysis': {'results': {}}, 'null': {'results': {}, 'repetitions_detail': {}}}
        rep['null']['session_status'][sid] = rs['status']
        if ex:
            fs['excluded'] = 'synthetic excluded'
        for pi, p in enumerate(C.PIPES):
            auc = {a: .6 + pi*.1 + ai*.007 + si*.003 for ai, a in enumerate(C.arms(DS))}
            within = {a: x-.04 for a, x in auc.items()}
            train = {a: 460.8-ai for ai, a in enumerate(C.arms(DS))}
            delta = {'R_minus_C': auc['R']-auc['C'], 'within_R_minus_C': within['R']-within['C'],
                     'Rm_minus_RG': auc['Rm']-auc['RG'], 'R3_minus_C3': auc['R3']-auc['C3']}
            rs['analysis']['results'][p] = {'auc': auc, 'within_auc': within, 'delta': delta, 'mean_n_train': train}
            for a in C.arms(DS):
                fs[f'{p}/{a}'] = {'auc': auc[a], 'auc_within_char': within[a], 'train_size_mean': train[a],
                                  'flags_any_nonfinite': False, 'flags_any_constant_scores': False, 'n_skipped_small_train': 0}
            nr, nc = .5+pi*.01+si*.002, .49+pi*.01+si*.002
            rs['null']['results'][p] = {'R': nr, 'C': nc, 'delta': nr-nc}
            rs['null']['repetitions_detail'][p] = [{a: {'mean_n_train': train[a]} for a in ('R', 'C')} for _ in range(5)]
            for i in range(5):
                fs.setdefault(f'null{i}', {})
                for a, v in [('R', nr), ('C', nc)]:
                    fs[f'null{i}'][f'{p}/{a}'] = {**fs[f'{p}/{a}'], 'auc': v}
        formal[DS, sub, 'main']['sessions'][sid] = {k: v for k, v in fs.items() if not k.startswith('null')}
        formal[DS, sub, 'null']['sessions'][sid] = {k: v for k, v in fs.items() if '/' not in k}
        rep['sessions'].append(rs)
    update_summaries(rep)
    return formal, {(DS, sub): rep}


def update_summaries(rep):
    kept = [s for s in rep['sessions'] if s['status'] == 'ok']
    for p in C.PIPES:
        rep['subject_results'][p] = {key: {a: C.avg(s['analysis']['results'][p][key][a] for s in kept)
            for a in (C.arms(DS) if key != 'delta' else ('R_minus_C', 'within_R_minus_C', 'Rm_minus_RG', 'R3_minus_C3'))}
            for key in ('auc', 'within_auc', 'delta')}
        rep['null']['subject_results'][p] = {a: C.avg(s['null']['results'][p][a] for s in kept) for a in ('R', 'C', 'delta')}


def run(f, r):
    return C.compare_records(f, r, [(DS, 2)])


class CompareTests(unittest.TestCase):
    def test_equal(self):
        f, r = fixture()
        out = run(f, r)
        self.assertEqual(out['status'], 'consistent', out)
        self.assertEqual(out['distributions']['P1/main/auc/R']['all']['max'], 0.)

    def test_arm_difference_point02(self):
        f, r = fixture()
        for s in r[DS, 2]['sessions']:
            s['analysis']['results']['P1']['auc']['RG'] += .02
            s['analysis']['results']['P1']['delta']['Rm_minus_RG'] -= .02
        update_summaries(r[DS, 2])
        out = run(f, r)
        d = out['distributions']['P1/main/auc/RG']['all']
        self.assertAlmostEqual(d['max'], .02)
        self.assertEqual(d['exceeds']['0.01'][0]['subject'], 2)
        self.assertTrue(out['expected_possible'])
        self.assertNotEqual(out['status'], 'consistent')

    def test_missing_subject_and_both_absent(self):
        f, r = fixture()
        self.assertEqual(run(f, {})['missing'][0]['absent'], ['independent'])
        out = C.compare_records({}, {}, [(DS, 2)])
        self.assertEqual(set(out['missing'][0]['absent']), {'main', 'null', 'independent'})

    def test_missing_null(self):
        f, r = fixture()
        del f[DS, 2, 'null']
        self.assertEqual(run(f, r)['missing'][0]['absent'], ['null'])

    def test_session_exclusions(self):
        f, r = fixture()
        r[DS, 2]['sessions'][1]['status'] = 'excluded'
        r[DS, 2]['null']['session_status']['1'] = 'excluded'
        update_summaries(r[DS, 2])
        self.assertTrue(any(x['field'].endswith('/excluded') for x in run(f, r)['unexpected']))

    def test_run_exclusions(self):
        f, r = fixture()
        f[DS, 2, 'main']['sessions']['0']['excluded_runs'] = ['0']
        self.assertTrue(any(x['field'].endswith('/excluded_runs') for x in run(f, r)['unexpected']))

    def test_missing_nonfinite_and_null(self):
        for value in (C.MISSING, None, float('nan'), float('inf'), '0.7'):
            with self.subTest(value=value):
                f, r = fixture()
                row = f[DS, 2, 'main']['sessions']['0']['P1/R']
                if value == C.MISSING:
                    del row['auc']
                else:
                    row['auc'] = value
                self.assertTrue(run(f, r)['unexpected'])

    def test_pipeline_mapping_swap(self):
        f, r = fixture()
        for s in r[DS, 2]['sessions']:
            results = s['analysis']['results']
            results['P1'], results['P2'] = results['P2'], results['P1']
        update_summaries(r[DS, 2])
        out = run(f, r)
        self.assertAlmostEqual(out['distributions']['P1/main/auc/R']['all']['max'], .1)
        self.assertTrue(out['distributions']['P2/main/auc/C']['all']['exceeds']['0.01'])

    def test_summary_mapping_swap(self):
        f, r = fixture()
        sr = r[DS, 2]['subject_results']
        sr['P1'], sr['P2'] = sr['P2'], sr['P1']
        self.assertTrue(any('rep_summary' in x['field'] for x in run(f, r)['unexpected']))

    def test_training_and_window(self):
        f, r = fixture()
        r[DS, 2]['sessions'][0]['sfreq'] = 250
        r[DS, 2]['sessions'][0]['analysis']['results']['P1']['mean_n_train']['R'] += 1
        out = run(f, r)
        self.assertTrue(any('/sfreq' in x['field'] for x in out['unexpected']))
        self.assertTrue(any('/train_mean/P1/R' in x['field'] for x in out['unexpected']))

    def test_secondary_unavailable(self):
        f, r = fixture()
        for sid, fs in f[DS, 2, 'main']['sessions'].items():
            for p in C.PIPES:
                for a in ('RG', 'Rm'):
                    fs[f'{p}/{a}'].update(auc=None, auc_within_char=None, n_skipped_small_train=1)
                    rs = r[DS, 2]['sessions'][int(sid)]['analysis']['results'][p]
                    rs['auc'][a] = rs['within_auc'][a] = None
                    rs['delta']['Rm_minus_RG'] = None
                    r[DS, 2]['sessions'][int(sid)]['analysis'].setdefault('seeds', {}).setdefault(p, {})['0'] = {
                        a: {'folds': [{'skip': 'train_class_lt_10'}]} for a in ('RG', 'Rm')}
        update_summaries(r[DS, 2])
        self.assertEqual(run(f, r)['status'], 'consistent')

    def test_cli_synthetic(self):
        f, r = fixture()
        with tempfile.TemporaryDirectory(dir=C.ROOT) as td:
            root = Path(td)
            for (ds, sub, kind), obj in f.items():
                p = root/'f'/ds/f'{sub}-{kind}.json'
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps(obj))
            p = root/'r'/DS/'2.json'
            p.parent.mkdir(parents=True)
            p.write_text(json.dumps(r[DS, 2]))
            proc = subprocess.run([sys.executable, str(C.ROOT/'compare.py'), str(root/'f'), str(root/'r'),
                '--datasets', DS, '--output', str(root/'out')], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2, proc.stderr)  # 3..10 missing on both sides
            out = json.loads((root/'out'/'compare.json').read_text())
            self.assertEqual(len(out['subjects']), 1)
            self.assertEqual(len(out['missing']), 8)
            self.assertIn('超阈值被试清单', (root/'out'/'compare.md').read_text())


if __name__ == '__main__':
    mutate = '--mutant' in sys.argv
    if mutate:
        sys.argv.remove('--mutant')
        # Same suite, actual comparison function replaced with an always-consistent result.
        with patch.object(C, 'compare_records', return_value={
                'status': 'consistent', 'missing': [], 'unexpected': [], 'expected_possible': [],
                'distributions': {}, 'subjects': []}):
            unittest.main(verbosity=2)
    else:
        unittest.main(verbosity=2)
