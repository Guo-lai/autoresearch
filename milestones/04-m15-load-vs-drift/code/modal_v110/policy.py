FINAL_STATUSES={'done','excluded','failed','unreadable'}
def stop_reason(row):
    out=row.get('outcome',{})
    if out.get('kind')=='frozen_mismatch': return 'FROZEN_v1.10 mismatch: '+out.get('error','')
    if row['kind']=='analyze' and not out.get('result_written'):
        if out.get('returncode') and 'JobError: unexpected channel-set failure' in out.get('error',''):
            return 'Deterministic channel-set stop: '+row['sub']+'/'+row['ses']+'\n'+out['error']
        if row['attempt']>=3 and out.get('kind')!='launcher_error':
            return 'Frozen formal session failed to write output after 3 attempts: '+row['sub']+'/'+row['ses']+'\n'+out.get('error','')
    return None
