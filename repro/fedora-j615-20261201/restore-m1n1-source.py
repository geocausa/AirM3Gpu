#!/usr/bin/env python3
"""Apply only the reviewed delta to a clean, exact m1n1 checkout."""
import gzip,hashlib,json,shutil,subprocess,sys
from pathlib import Path
x=Path(__file__).resolve().parent/'m1n1'
r=Path(sys.argv[1]).resolve()
def git(*args):
    return subprocess.check_output(['git','-C',str(r),*args],text=True).strip()
assert git('rev-parse','HEAD')==(x/'base-commit.txt').read_text().strip()
assert not git('status','--porcelain'), 'checkout must be clean'
files=json.loads((x/'added-files.json').read_text())
for name,h in files.items():
    p=x/'added'/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==h
    assert not (r/name).exists(), name
patch=gzip.decompress((x/'tracked.patch.gz').read_bytes())
subprocess.run(['git','-C',str(r),'apply','--check','-'],input=patch,check=True)
subprocess.run(['git','-C',str(r),'apply','-'],input=patch,check=True)
for name in files:
    dst=r/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(x/'added'/name,dst)
print('PASS: pinned tracked delta and 18 added source files applied')
