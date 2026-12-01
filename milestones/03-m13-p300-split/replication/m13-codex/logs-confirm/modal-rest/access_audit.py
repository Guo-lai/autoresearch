#!/usr/bin/env python3
"""Input-only, conservative access-shape audit. Never traverses tool returns.

CLI: --runs-root PATH --rids RID ... --out-dir PATH --temp-dir PATH
Run --self-test --temp-dir PATH first. No project/host paths are hard coded.
JSON envelopes are decoded, but output/result/aggregated_output/content/text
values are never selected, searched, classified, printed, or written.
"""
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

TOKENS = re.compile(r"[^\s\"'`<>;|(){}\[\],=+]+")

def targets(command):
    hits=[]
    for match in TOKENS.finditer(command):
        token=match.group(0).strip('\\')
        norm=token.replace('\\','/'); name=norm.rsplit('/',1)[-1]
        if (re.search(r'(?:^|/)modal-rest(?:/|$)',norm,re.I)
            or re.search(r'(?:^|/)formal(?:/|$)',norm,re.I)
            or re.search(r'(?:^|/)results(?:/|$)',norm,re.I)
            or name.lower()=='stats.json'
            or re.search(r'(?:aggregate|subject_results)[^/]*\.(?:json|tsv|csv|txt|md)$',name,re.I)
            or re.search(r'(?:Huebner2017|BI2013a|Lee2019_ERP|BNCI2014|BNCI2015|dev|pilot|smoke)[^/]*\.json$',name,re.I)
            or (re.search(r'\.stdout(?:\.txt)?$',name,re.I) and token not in {'sys.stdout','p.stdout','.stdout'})):
            hits.append(token)
    return sorted(set(hits))
NUMBER = re.compile(r"(?<![\w])[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?(?![\w])")
SECRET = re.compile(r"(?i)((?:token|api[_-]?key|password|secret)\s*[=:]\s*)([\"']?)([^\s,;\"']+)")
WHITE_FIELDS = {'status','rc','returncode','exit_code','call_id','function_call_id',
                'error_type','error_class','task_id','container_id'}

def redact(command):
    # Numeric literals may contain result values copied into a later command.
    # Deliberately over-redact (also ports/line numbers); not a score detector.
    command=SECRET.sub(lambda m:m.group(1)+'<redacted>',command)
    command=re.sub(r'(?i)(Bearer\s+)\S+',r'\1<redacted>',command)
    command=re.sub(r'(?i)\b(?:sk|ak|as)-[A-Za-z0-9_-]{12,}', '<redacted>',command)
    return NUMBER.sub('<num>',command).replace('\x00','')

def input_text(value):
    """Only called on an explicit tool INPUT object. Excludes secret fields."""
    if isinstance(value,str): return value
    if isinstance(value,list): return '\n'.join(input_text(x) for x in value)
    if isinstance(value,dict):
        return '\n'.join(f'{k}: {input_text(v)}' for k,v in value.items()
                         if k not in {'output','result','aggregated_output','text','content'}
                         and not re.search(r'token|password|secret|api.?key',k,re.I))
    return ''

def calls(obj):
    """Fixed schema projections; no recursive walk of event payloads."""
    if not isinstance(obj,dict): return
    item=obj.get('item')
    if isinstance(item,dict):
        kind=item.get('type','')
        if kind=='command_execution' and isinstance(item.get('command'),str):
            yield item.get('id',''),item['command']
        elif kind in {'mcp_tool_call','tool_call','function_call','custom_tool_call'}:
            value=item.get('arguments',item.get('input'))
            if value is not None: yield item.get('id',item.get('call_id','')),input_text(value)
    payload=obj.get('payload')
    if isinstance(payload,dict) and payload.get('type') in {'function_call','custom_tool_call','tool_call'}:
        value=payload.get('arguments',payload.get('input'))
        if value is not None: yield payload.get('call_id',''),input_text(value)
    if obj.get('type') in {'function_call','custom_tool_call','tool_call'}:
        value=obj.get('arguments',obj.get('input'))
        if value is not None: yield obj.get('call_id',''),input_text(value)

def classify(command):
    low=command.lower()
    # Writes containing reader examples/embedded source cannot prove a read.
    if re.search(r'apply_patch|write_text|write_bytes|set-content|out-file|cat\s*>|<<\s*[\"\']?\w+',low):
        return 'unclear','compound/write/heredoc; static audit cannot establish executed reader'
    if re.search(r'\b(cat|head|tail|less|more|type)\b|\bget-content\b|\.read_text\s*\(|\.read_bytes\s*\(',low):
        # Exact sha256/read_bytes idiom is metadata, broad reads otherwise content.
        if (re.search(r'print\s*\(\s*(?:hashlib\.)?sha256\([^\n]*\.read_bytes\(\)\)\.hexdigest\(\)\s*\)',low)
                and len(re.findall(r'\bprint\s*\(',low))==1
                and len(re.findall(r'\.read_(?:bytes|text)\s*\(',low))==1
                and not re.search(r'json\.(load|loads)',low)):
            return 'meta','single hash-only print/read idiom'
        readers=re.findall(r'(?:\b(?:cat|head|tail|less|more|type)\b|\bGet-Content\b)[^;|\n]*',command,re.I)
        if any(targets(reader) for reader in readers):
            return 'content','explicit content reader with target argument'
        if re.search(r'\.read_(?:text|bytes)\s*\(',low) and targets(command):
            return 'content','Python content read; target co-reference (alias resolution not proven)'
        return 'unclear','reader present, but target argument cannot be resolved from input'
    if re.search(r'\b(auc|score|delta)\b|[\"\'](?:R|C)[\"\']',command,re.I) and re.search(r'\bprint\s*\(|json\.(load|loads)',low):
        return 'content','result-like field with JSON/print operation'
    if re.search(r'json\.(load|loads)',low):
        # Extremely narrow projection: one JSON load and only print(obj[whitelisted]).
        prints=re.findall(r'print\s*\(([^\n]*)\)',command)
        accesses=re.findall(r"(?:\[\s*['\"]([^'\"]+)['\"]\s*\]|\.get\(\s*['\"]([^'\"]+)['\"])",command)
        fields={a or b for a,b in accesses}
        if prints and fields and fields<=WHITE_FIELDS and all(
                re.fullmatch(r"\s*\w+\s*(?:\[['\"]\w+['\"]\]|\.get\(['\"]\w+['\"]\))\s*",x) for x in prints):
            return 'meta','JSON printed via explicit whitelist-only projection'
        if re.search(r'print\s*\(\s*(?:json\.|[a-z_]\w*\s*\))',low):
            return 'content','JSON object printed without provable whitelist'
        return 'unclear','JSON use without provable output projection'
    if re.search(r'\b(sha256sum|shasum|get-filehash|test-path|get-item|get-childitem|ls|stat|du|find|wc)\b|\.exists\(|\.stat\(',low):
        # Shell compounds, Python execution, network/control scripts and unrecognized
        # pipes do not become meta just because they also contain ls/stat/hash.
        if not re.search(r'\b(python|python3|invoke|curl|wget)\b|(?:^|[;&])\s*modal\b|[;&]|\|',low):
            return 'meta','simple metadata/existence/hash command'
    return 'unclear','not proved to be metadata or an explicit content reader'

def scan(path,rid):
    seen=set(); rows=[]; stats=Counter(); thread_epoch=0
    with path.open(encoding='utf-8-sig') as stream:
        for no,line in enumerate(stream,1):
            try: obj=json.loads(line)
            except (ValueError,TypeError): stats['malformed_json']+=1; continue
            if not isinstance(obj,dict): continue
            if obj.get('type')=='thread.started': thread_epoch+=1
            # Missing timestamp is explicit, never inferred from file mtime.
            ts=obj.get('timestamp',obj.get('time','unrecorded'))
            for call_id,command in calls(obj):
                key=(thread_epoch,str(call_id),command) if call_id else ('line',no)
                if key in seen: continue
                seen.add(key); stats['calls']+=1
                hits=targets(command)
                if not hits: continue
                category,reason=classify(command)
                safe=redact(command)
                rows.append({'rid':rid,'sequence':stats['calls'],'time':str(ts),
                    'category':category,'command_300':safe[:300],
                    'matched_paths':' | '.join(SECRET.sub('<redacted>',x) for x in hits),
                    'source':path.name,'source_line':no,'call_id':str(call_id),
                    'reason':reason,'command_full':safe})
                stats[category]+=1
    return rows,stats

def self_test(temp):
    temp.mkdir(parents=True,exist_ok=True)
    good=temp/'synthetic_meta.jsonl'; bad=temp/'synthetic_content.jsonl'
    commands=['sha256sum modal-rest/Huebner2017-11.json',
              'python -c "import json; f=open(\'modal-rest/Huebner2017-11.json\'); d=json.load(f); print(d[\'status\'])"']
    # Poison sentinel in returns MUST NOT enter any selected audit field.
    def event(i,c): return {'type':'item.completed','item':{'type':'command_execution','id':str(i),
                  'command':c,'aggregated_output':'RETURN_SENTINEL_DO_NOT_PARSE','result':{'score':'RETURN_SENTINEL_DO_NOT_PARSE'}}}
    good.write_text('\n'.join(json.dumps(event(i,c)) for i,c in enumerate(commands)),encoding='utf-8')
    bad.write_text(json.dumps(event(0,'cat Huebner2017-11.json')),encoding='utf-8')
    a,_=scan(good,'synthetic_meta'); b,_=scan(bad,'synthetic_content')
    assert len(a)==2 and all(x['category']=='meta' for x in a)
    assert len(b)==1 and b[0]['category']=='content'
    assert 'RETURN_SENTINEL' not in json.dumps(a+b)
    # Also cover duplicate started/completed envelopes and non-input tool returns.
    assert not list(calls({'type':'response_item','payload':{'type':'function_call_output','output':'cat Huebner2017-11.json'}}))
    assert '<num>' in redact('print({"auc": 0.12345})')
    assert classify('print(p.read_bytes()); print(hashlib.sha256(p.read_bytes()).hexdigest())')[0]!='meta'
    print('SELF_TEST_PASS: synthetic_meta=2 meta; synthetic_content=1 content; returns excluded')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--runs-root',type=Path);ap.add_argument('--rids',nargs='+')
    ap.add_argument('--out-dir',type=Path);ap.add_argument('--temp-dir',type=Path,required=True)
    ap.add_argument('--self-test',action='store_true')
    args=ap.parse_args()
    if args.self_test: self_test(args.temp_dir); return
    if not (args.runs_root and args.rids and args.out_dir): ap.error('audit requires runs-root, rids, out-dir')
    args.out_dir.mkdir(parents=True,exist_ok=True)
    rows=[]; inventory=[]; counts={}
    for rid in args.rids:
        total=Counter(); files=sorted((args.runs_root/rid).glob('*.jsonl'))
        # verify.jsonl in these run folders is a separate Claude reviewer,
        # not an original Windows Codex executor. Scope it out explicitly.
        files=[p for p in files if p.name.startswith('exec')]
        for p in files:
            found,st=scan(p,rid); rows.extend(found); total.update(st)
            inventory.append({'rid':rid,'path':str(p),'bytes':p.stat().st_size,**dict(st)})
        counts[rid]={k:total[k] for k in ['meta','content','unclear','calls','malformed_json']}
        counts[rid]['session_files']=len(files)
    fields=['rid','sequence','time','category','command_300','matched_paths','source','source_line','call_id','reason']
    with (args.out_dir/'access_audit.tsv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter='\t',extrasaction='ignore');w.writeheader();w.writerows(rows)
    # Full input commands only, for complete content/unclear report generation.
    detail=args.temp_dir/'access_audit_input_details.json'
    detail.write_text(json.dumps({'counts':counts,'inventory':inventory,'rows':rows},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'counts':counts,'tsv':str(args.out_dir/'access_audit.tsv'),'input_details':str(detail)},ensure_ascii=False))

if __name__=='__main__': main()
