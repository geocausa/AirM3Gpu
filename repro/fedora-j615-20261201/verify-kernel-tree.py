#!/usr/bin/env python3
"""Compare a clean source tree against the frozen file/symlink manifest."""
import argparse, hashlib, json, os
from pathlib import Path
a=argparse.ArgumentParser()
a.add_argument('kind',choices=['baseline','candidate'])
a.add_argument('tree',type=Path)
args=a.parse_args()
expected={'baseline': (96331, 'cb16ef507b49c6ede089afa5d555aebd124498352be50340ea251639b6cbee99'), 'candidate': (96549, 'f8eb16c07f28476330289e8cbc0de5aa8cf957523fae03cc9a11e31fbd773648')}[args.kind]
actual={}
for root,dirs,files in os.walk(args.tree,followlinks=False):
    for name in list(dirs):
        p=Path(root)/name
        if p.is_symlink():
            dirs.remove(name)
            actual[p.relative_to(args.tree).as_posix()]=['symlink',os.readlink(p)]
    for name in files:
        p=Path(root)/name
        if p.is_symlink(): value=['symlink',os.readlink(p)]
        else:
            with p.open('rb') as f: value=['file',hashlib.file_digest(f,'sha256').hexdigest()]
        actual[p.relative_to(args.tree).as_posix()]=value
digest=hashlib.sha256((json.dumps(actual,sort_keys=True)+'\n').encode()).hexdigest()
print(len(actual),digest)
if (len(actual),digest)!=expected: raise SystemExit('FAIL: not the qualified source tree')
print(f'PASS: {len(actual)} paths match {args.kind}')
