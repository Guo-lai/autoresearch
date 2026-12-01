#!/usr/bin/env python3
"""REVIEW-ONLY DRAFT. No download, cloud call, or analysis. Not executed here.

Verify every headerless relative-path<TAB>sha256 entry under MNE_DATA after
download/extraction. The manifest digest must come from the trusted local copy,
not from the same cloud download as the data. No score/result files are read.
"""
import argparse
import hashlib
import re
import os
from pathlib import Path, PurePosixPath

EXPECTED_SUBJECTS={2,3,4,5,6,8}
DIRECTORY_ROWS={
    'MNE-llp-data/zenodo/5831826/subject06/block_without_optical',
    'MNE-llp-data/zenodo/5831826/subject08/presession',
}

def sha256_file(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):
            digest.update(block)
    return digest.hexdigest()

def verify_huebner_inputs(mne_data, manifest, trusted_manifest_sha256):
    root=Path(mne_data).resolve(strict=True)
    table=Path(manifest).resolve(strict=True)
    if not re.fullmatch(r'[0-9a-fA-F]{64}',trusted_manifest_sha256):
        raise ValueError('trusted manifest digest required')
    if sha256_file(table)!=trusted_manifest_sha256.lower():
        raise RuntimeError('manifest identity mismatch; analysis prohibited')
    # All failure messages disclose only a file path / error class, never data.
    entries={}; directories=set(); subjects=set()
    for line_no,line in enumerate(table.read_text(encoding='utf-8-sig').splitlines(),1):
        fields=line.split('\t')
        if len(fields)!=2: raise ValueError(f'invalid manifest row {line_no}')
        rel,expected=fields
        pp=PurePosixPath(rel)
        if (pp.is_absolute() or '..' in pp.parts or '\\' in rel or ':' in rel
                or not rel.startswith('MNE-llp-data/')):
            raise ValueError(f'unsafe manifest row {line_no}')
        match=re.search(r'(?:^|/)subject(\d+)(?:/|$)',rel)
        if not match or int(match.group(1)) not in EXPECTED_SUBJECTS:
            raise ValueError(f'unexpected subject in manifest row {line_no}')
        if rel in entries or rel in directories: raise ValueError(f'duplicate manifest path: {rel}')
        if not expected and rel in DIRECTORY_ROWS:
            directories.add(rel)
        elif re.fullmatch(r'[0-9a-fA-F]{64}',expected):
            entries[rel]=expected.lower()
        else:
            raise ValueError(f'invalid digest in manifest row {line_no}')
        subjects.add(int(match.group(1)))
    if not entries or subjects!=EXPECTED_SUBJECTS or directories!=DIRECTORY_ROWS:
        raise RuntimeError('incomplete baseline subject coverage; analysis prohibited')
    failures=[]
    for rel,expected in [*entries.items(), *((p,None) for p in directories)]:
        p=root.joinpath(*PurePosixPath(rel).parts)
        try:
            # Reject every symlink component to keep the input boundary explicit.
            cursor=root
            for part in PurePosixPath(rel).parts:
                cursor=cursor/part
                if cursor.is_symlink(): raise ValueError('symlink')
            resolved=p.resolve(strict=True)
            if not resolved.is_relative_to(root):
                raise ValueError('outside root or not a regular file')
            if expected is None:
                if not resolved.is_dir(): raise ValueError('expected baseline directory')
            elif not resolved.is_file() or sha256_file(resolved)!=expected:
                failures.append((rel,'sha256_mismatch_or_not_file'))
        except (OSError,ValueError): failures.append((rel,'missing_or_unsafe'))
    # Reject any extra file in the six input subject trees. Otherwise a loader
    # could silently consume an input which the baseline never authenticated.
    for subject in EXPECTED_SUBJECTS:
        tree=root/'MNE-llp-data'/'zenodo'/'5831826'/f'subject{subject:02d}'
        def walk_error(exc): raise exc
        for parent,dirs,files in os.walk(tree,followlinks=False,onerror=walk_error):
            for name in dirs+files:
                p=Path(parent)/name
                rel=p.relative_to(root).as_posix()
                if p.is_symlink(): failures.append((rel,'unexpected_symlink'))
                elif name in files and rel not in entries: failures.append((rel,'unlisted_file'))
    if failures:
        # The caller must not catch this and continue analysis.
        raise RuntimeError('input gate rejected: '+ '; '.join(f'{p}:{kind}' for p,kind in failures))
    return {'status':'verified','files':len(entries),'directories':len(directories),'subjects':sorted(subjects)}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mne-data',required=True,type=Path)
    parser.add_argument('--manifest',required=True,type=Path)
    parser.add_argument('--trusted-manifest-sha256',required=True)
    args=parser.parse_args()
    result=verify_huebner_inputs(args.mne_data,args.manifest,args.trusted_manifest_sha256)
    print('status='+result['status']+'; files='+str(result['files']))

if __name__=='__main__': main()
