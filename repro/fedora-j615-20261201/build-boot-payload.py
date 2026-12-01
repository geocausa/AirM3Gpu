#!/usr/bin/env python3
"""Offline-only payload composer for the exact qualified Fedora stock layout.
Never accepts an output under /boot, /efi, /dev, /sys or /proc; refuses overwrite.
No boot selection, disk writes or firmware extraction is performed.
"""
import argparse, hashlib, struct, subprocess, tempfile, zlib
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--stock',type=Path,required=True,help='local copied stock boot.bin')
p.add_argument('--stock-prefix',type=Path,required=True,help='matching distro /usr/lib/m1n1/m1n1.bin')
p.add_argument('--stage2',type=Path,required=True)
p.add_argument('--j615-dtb',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
a=p.parse_args()
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok:raise SystemExit(msg)
out=a.output.resolve()
require(not any(out.is_relative_to(Path(d)) for d in ['/boot','/efi','/dev','/sys','/proc']), 'output must be outside live boot paths')
require(not a.output.exists() and not a.output.is_symlink(), 'refusing overwrite')
b=a.stock.read_bytes(); prefix=a.stock_prefix.read_bytes()
require(sha(b)=='3781d6d2997bc083512724794d9200052b036c446ad808b51a12fcf7743d879b','unknown stock layout: stop and review; never relax this check blindly')
require(b.startswith(prefix) and len(prefix)==5373968,'stock package prefix mismatch')
stage=a.stage2.read_bytes(); dtb=a.j615_dtb.read_bytes()
require(sha(stage)=='fb60a99fd9486bd7ad8dce7736f0c832f38fc9aa5ad0f38de1b55827508d4d9d','stage2 not exact tested build')
require(sha(dtb)=='e5e8ba3e8149151ff591e005baf1ee97322f8385392f4514a80c57e888599895','J615 DTB not exact tested build')
def compat(data):
    with tempfile.NamedTemporaryFile() as f:
        f.write(data);f.flush()
        return subprocess.check_output(['fdtget','-t','s',f.name,'/','compatible'],text=True).split()
require('apple,j615' in compat(dtb),'wrong replacement DTB')
i=len(prefix);parts=[];indices=[]
while b[i:i+4]==bytes.fromhex('d00dfeed'):
    n=struct.unpack_from('>I',b,i+4)[0]
    require(40<=n<=len(b)-i,'invalid FDT size')
    old=b[i:i+n];c=compat(old)
    if 'apple,j615' in c: indices.append(len(parts));parts.append(dtb)
    else:parts.append(old)
    i+=n
require(len(parts)==51 and indices==[40],'unexpected stock DTB topology')
tail=b[i:]
require(tail.startswith(bytes.fromhex('1f8b08')),'stock compressed U-Boot missing')
z=zlib.decompressobj(31);z.decompress(tail)
require(z.eof and not z.unused_data,'unexpected trailing payload')
cfg=b'chosen.asahi,t8122-gpu=1\nchosen.asahi,t8122-gpu-power-standin=1\nchosen.asahi,t8122-dcp=1\n'
result=stage+b''.join(parts)+tail+cfg
require(sha(result)=='ceec0058d241a624433876f7ac9f786c084e702daf9d3c356894208396e622ec','payload differs from qualified build')
with a.output.open('xb') as f:f.write(result)
print('PASS:',sha(result),len(result),'bytes; offline candidate only')
