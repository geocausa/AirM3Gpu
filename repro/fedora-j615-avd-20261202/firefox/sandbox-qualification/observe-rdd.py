#!/usr/bin/env python3
"""Outside-process observer. No injection, ptrace, camera capture or sandbox changes."""
import pathlib,sys,time,json,os,re
d=pathlib.Path(sys.argv[1]); end=time.monotonic()+float(sys.argv[2])
proc=pathlib.Path('/proc')
def fields(p):
    return dict(x.split(':',1) for x in (p/'status').read_text().splitlines() if ':' in x)
def snapshot(root):
    # Follow descendants only; never inspect unrelated processes' fds/maps.
    pending=[root]; visited=set()
    while pending:
        pid=pending.pop()
        if pid in visited:continue
        visited.add(pid)
        p=proc/str(pid)
        try:
            for task in (p/'task').iterdir():
                try:pending.extend(map(int,(task/'children').read_text().split()))
                except (FileNotFoundError,ProcessLookupError,PermissionError):pass
            f=fields(p)
            cmd=(p/'cmdline').read_bytes().split(b'\0')
            if f.get('Name','').strip()!='RDD Process' and b'rdd' not in cmd:continue
            maps=sorted({line.split()[-1] for line in (p/'maps').read_text().splitlines() if 'asahi_drv_video.so' in line})
            devs=[]
            for fd in (p/'fd').iterdir():
                try:
                    dest=os.readlink(fd)
                    if re.fullmatch(r'/dev/(video|media)\d+',dest):devs.append(dest)
                except (FileNotFoundError,ProcessLookupError,PermissionError):pass
            yield {'pid':pid,'seccomp':f.get('Seccomp','').strip(),'filters':f.get('Seccomp_filters','').strip(),'no_new_privs':f.get('NoNewPrivs','').strip(),'maps':maps,'devices':sorted(set(devs))}
        except (FileNotFoundError,ProcessLookupError,PermissionError):continue
with (d/'rdd-observations.jsonl').open('x') as out:
    while time.monotonic()<end:
        if (d/'browser.pid').exists():
            try:
                root=int((d/'browser.pid').read_text())
                for record in snapshot(root):
                    record['monotonic']=time.monotonic()
                    out.write(json.dumps(record)+'\n');out.flush()
            except (ValueError,FileNotFoundError):pass
        if (d/'observer-stop').exists():break
        time.sleep(.15)
