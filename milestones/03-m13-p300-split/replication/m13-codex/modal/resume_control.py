"""Resume a sealed M13 dispatch; local work is limited to small files.

Persist Modal call IDs before waiting, so a second controller can reconnect.
Completed developer runs and confirmation files are never rerun.
"""
import argparse, csv, datetime, hashlib, io, json, os, subprocess, sys, time
import aiohttp
from decimal import Decimal
from pathlib import Path
from modal_control import FIXED, statuses, total_cost, write_file, ws


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--work-root', required=True)
    ap.add_argument('--rep-root', required=True)
    a = ap.parse_args()
    w = Path(a.work_root).resolve()
    rep = a.rep_root.rstrip('/')
    log = rep + '/logs-confirm/modal-rest'
    os.environ['M13_PAYLOAD_DIR'] = str(w / 'payload')
    import modal
    import modal_rep as m
    s = json.loads((w / 'progress.json').read_bytes())
    if s.get('recovery'):
        raise RuntimeError('Recovery ledger exists: use recovery_control.py to preserve attempt limits')
    first = 'resume' not in s
    resume = s.setdefault('resume', {'dispatch': '<run-id>', 'calls': [],
        'prior_submitted': s['submitted'], 'prior_retrieved': s['retrieved'],
        'interrupted_jobs': [], 'baseline_month_usd': None})
    rows = list(csv.DictReader(io.StringIO((w / 'status.tsv').read_text()), delimiter='\t'))
    fields = ['dataset','subject','attempt','rc','elapsed_s','peak_rss_kib','stage','status']

    def store(name, raw):
        if isinstance(raw, str): raw = raw.encode()
        (w / name.replace('/', '__')).write_bytes(raw)
        write_file(log + '/' + name, raw)

    def snapshot():
        s['updated_utc8'] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()
        store('progress.json', json.dumps(s, indent=2))
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=fields, delimiter='\t', lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)
        store('status.tsv', out.getvalue())

    def bill(label):
        p = subprocess.run([sys.executable,'-B','-m','modal','billing','report','--for','this month','--json'], capture_output=True)
        store('billing-' + label + '.stdout', p.stdout)
        store('billing-' + label + '.stderr', p.stderr)
        store('billing-' + label + '.command.txt', 'modal billing report --for "this month" --json\nrc=' + str(p.returncode) + '\n')
        if p.returncode: raise RuntimeError('billing query failed; no new submissions')
        cost = total_cost(p.stdout)
        s['current_month_usd'] = str(cost)
        snapshot()
        return cost

    current = statuses(rep)
    done = {(x['dataset'],x['subject']) for x in current if x['status'] in ('ok','excluded')}
    pending = [x for x in FIXED if x not in done]
    if first:
        (w / 'progress-before-resume.json').write_bytes((w / 'progress.json').read_bytes())
        (w / 'status-before-resume.tsv').write_bytes((w / 'status.tsv').read_bytes())
        interrupted = [tuple(x) for x in s.get('active_batch', []) if tuple(x) not in done]
        resume['interrupted_jobs'] = interrupted
        resume['initial_statuses'] = current
        resume['note'] = 'Previous controller absent; previous Modal app stopped. Seven unreturned analyses consumed attempt 1; rc, elapsed and memory unavailable. Developer jobs reused.'
        for d, subject in interrupted:
            rows[:] = [r for r in rows if (r['dataset'],int(r['subject'])) != (d,subject)]
            rows.append(dict(dataset=d,subject=subject,attempt=1,rc='',elapsed_s='',peak_rss_kib='',stage='analysis',status='interrupted_unretrieved'))
        s['state'] = 'resume_preflight'
        snapshot()
    interrupted = {tuple(x) for x in resume['interrupted_jobs']}

    def spawn(function, d, subject, stage):
        start = 2 if (d,subject) in interrupted else 1
        call = function.spawn(d, subject, start) if stage == 'analysis' else function.spawn(d, subject)
        record = dict(dataset=d,subject=subject,stage=stage,call_id=call.object_id,
                      attempt_start=start,submitted_utc8=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),received=False)
        resume['calls'].append(record)
        if stage == 'analysis':
            unique = done | interrupted | {(x['dataset'],x['subject']) for x in resume['calls'] if x['stage']=='analysis'}
            s['submitted'] = 2 + len(unique)
        snapshot()
        return record

    def wait_records(records, receive):
        waiting = [r for r in records if not r['received']]
        while waiting:
            progressed = False
            for r in list(waiting):
                result = get_result(r)
                if result is None: continue
                receive(r,result)
                r['received'] = True
                waiting.remove(r)
                snapshot()
                progressed = True
            if waiting:
                if not progressed: time.sleep(45)

    def get_result(record):
        try:
            return modal.FunctionCall.from_id(record['call_id']).get(timeout=0)
        except (TimeoutError, modal.exception.TimeoutError):
            return None
        except aiohttp.ClientConnectorError as e:
            count = record.get('output_fetch_connection_errors',0)+1
            record['output_fetch_connection_errors'] = count
            resume.setdefault('output_fetch_errors',[]).append({'call_id':record['call_id'],'error_type':type(e).__name__,'attempt':count})
            snapshot()
            if count >= 5:
                raise RuntimeError('repeated output-fetch connection failure; original call retained: '+record['call_id']) from e
            print('transient output-fetch connection error; retaining call '+record['call_id'],flush=True)
            return None

    def receive_download(record, result):
        s['downloads'].append(result)
        store('resume-downloads.json', json.dumps([x for x in s['downloads'] if (x['dataset'],x['subject']) in pending], indent=2))
        record['rc'] = result['rc']
        if result['rc'] != 0:
            s['blockers'].append('download/hash failed: ' + result['dataset'] + '-' + str(result['subject']) + ': ' + json.dumps(result.get('failures', [])))

    def receive_analysis(record, result):
        d, subject = record['dataset'], record['subject']
        key = d + '-' + str(subject)
        for suffix in ('stdout','stderr'): store(key + '.' + suffix, result[suffix])
        for item in result['attempt_logs']:
            for suffix in ('stdout','stderr'): store(key + '.attempt-' + str(item['attempt']) + '.' + suffix, item[suffix])
        rows[:] = [r for r in rows if not ((r['dataset'],int(r['subject'])) == (d,subject) and r['stage'] == 'pending')]
        for row in result['attempts']: rows.append(dict(row,stage='analysis',status=result['status']))
        if result.get('output') is not None:
            dest = rep + '/INDEPENDENT/' + d + '/' + str(subject) + '.json'
            disposition = write_file(dest,result['output'],protect=True)
            s.setdefault('transfers',[]).append(dict(dataset=d,subject=subject,bytes=len(result['output']),sha256=hashlib.sha256(result['output']).hexdigest(),destination=dest,disposition=disposition))
        record['rc'] = result['attempts'][-1]['rc']
        record['status'] = result['status']
        if record['rc'] != 0 or result['status'] not in ('ok','excluded'):
            s['blockers'].append('analysis unsuccessful: ' + key)
        # Counts mean unique completed transfers, including the two developers.
        s['retrieved'] = len({(x['dataset'],x['subject']) for x in s.get('transfers',[])})
        print('retrieved ' + key + ' rc=' + str(record['rc']) + ' status=' + str(record['status']), flush=True)

    try:
        for name in ('modal_rep.py','modal_control.py','resume_control.py'):
            write_file(rep + '/modal/' + name,(w / name).read_bytes())
        for name in ('resume-app-list.json','resume-container-list.json','progress-before-resume.json','status-before-resume.tsv'):
            if (w / name).exists(): store(name,(w / name).read_bytes())
        baseline = bill('resume-before')
        resume['baseline_month_usd'] = str(baseline)
        projection = Decimal(s['cost_projection']['forecast_45_usd'])
        review = w / 'dev__budget-review.json'
        if review.exists(): projection = max(projection,Decimal(json.loads(review.read_bytes())['conservative_forecast_45_usd']))
        resume['cost_gate'] = dict(month_usd=str(baseline),forecast_45_usd=str(projection),sum_usd=str(baseline+projection),pass_18=baseline+projection<=18)
        snapshot()
        if baseline >= 20 or baseline + projection > 18:
            raise RuntimeError('resume cost gate closed')
        with modal.enable_output(), m.app.run(detach=True):
            resume['app_id'] = m.app.app_id
            store('resume-environment.json',json.dumps(m.environment.remote(),indent=2))
            for offset in range(0,len(pending),20):
                batch = pending[offset:offset+20]
                if bill('resume-before-download-' + str(offset//20+1)) >= 20: raise RuntimeError('monthly $20 stop before download')
                s['state'] = 'resume_download'; s['active_batch'] = batch; snapshot()
                records = []
                for d,subject in batch:
                    prior = next((x for x in resume['calls'] if x['stage']=='download' and (x['dataset'],x['subject'])==(d,subject)),None)
                    records.append(prior or spawn(m.download,d,subject,'download'))
                wait_records(records,receive_download)
                if any(r.get('rc') != 0 for r in records): raise RuntimeError('download/hash gate failed; no analysis submitted')
                if bill('resume-after-download-' + str(offset//20+1)) >= 20: raise RuntimeError('monthly $20 stop after download')
            s['state'] = 'resume_analysis'; snapshot()
            queue = list(pending)
            active = []
            completed = 0
            while queue or active:
                while queue and len(active)<20:
                    d,subject = queue.pop(0)
                    prior = next((x for x in resume['calls'] if x['stage']=='analysis' and (x['dataset'],x['subject'])==(d,subject)),None)
                    record = prior or spawn(m.analyze,d,subject,'analysis')
                    if not record['received']: active.append(record)
                progressed = False
                for record in list(active):
                    result = get_result(record)
                    if result is None: continue
                    receive_analysis(record,result)
                    record['received'] = True
                    active.remove(record)
                    completed += 1
                    snapshot(); progressed = True
                    # Each group of up to 20 returned calls is a batch; check
                    # before replenishing slots as well as at final completion.
                    if queue or completed%20 == 0:
                        if bill('resume-analysis-check-' + str(completed)) >= 20:
                            resume['not_submitted_due_to_cost'] = queue
                            queue = []
                if active and not progressed: time.sleep(45)
            if resume.get('not_submitted_due_to_cost'):
                raise RuntimeError('monthly $20 stop; remaining jobs not submitted')
        s['state'] = 'completed' if not s['blockers'] else 'completed_with_errors'
    except Exception as e:
        s['state'] = 'blocked'
        s['blockers'].append(type(e).__name__ + ': ' + str(e)[:1200])
        print('BLOCKED ' + type(e).__name__ + ': ' + str(e)[:400],flush=True)
    finally:
        s['final_statuses'] = statuses(rep)
        try: bill('after')
        except Exception as e: s['blockers'].append('final billing unavailable: '+type(e).__name__)
        outstanding = [x for x in resume['calls'] if not x['received']]
        all_done = all(x['status'] in ('ok','excluded') for x in s['final_statuses'])
        if not outstanding and all_done:
            # Verify opaque transferred bytes before deleting the source Volume.
            records = s.get('transfers',[])
            code = '''import hashlib,json
from pathlib import Path
records=RECORDS
for record in records:
 p=Path(record['destination']);raw=p.read_bytes()
 assert len(raw)==record['bytes'],str(p)
 assert hashlib.sha256(raw).hexdigest()==record['sha256'],str(p)
print(json.dumps({'verified_transfer_count':len(records),'confirmation_count':sum('/INDEPENDENT/' in x['destination'] for x in records),'developer_count':sum('/dev/' in x['destination'] for x in records)}))
'''.replace('RECORDS',repr(records))
            check = json.loads(ws(code))
            assert check['confirmation_count']==45 and check['developer_count']==2
            store('pre-delete-transfer-check.json',json.dumps(check,indent=2))
            p = subprocess.run([sys.executable,'-B','-m','modal','volume','delete',m.VOLUME_NAME,'--yes'],capture_output=True)
            store('volume-delete.stdout',p.stdout); store('volume-delete.stderr',p.stderr)
            store('volume-delete.command.txt','modal volume delete ' + m.VOLUME_NAME + ' --yes\nrc=' + str(p.returncode) + '\n')
            s['volume_delete_rc'] = p.returncode
            if p.returncode: s['blockers'].append('Volume deletion failed')
        else:
            s['blockers'].append('Volume retained: outstanding calls or incomplete confirmation statuses')
        snapshot()
        print(json.dumps({k:s.get(k) for k in ('state','retrieved','current_month_usd','volume_delete_rc','blockers')}),flush=True)
    return 0 if s['state']=='completed' and not s['blockers'] else 2


if __name__ == '__main__': raise SystemExit(main())
