#!/usr/bin/env python3
import pathlib,sys,json,re
d=pathlib.Path(sys.argv[1]);expected='/usr/local/lib64/m3-avd-lab-161/asahi_drv_video.so'
records=[json.loads(line) for line in (d/'rdd-observations.jsonl').read_text().splitlines()]
active=[r for r in records if expected in r['maps'] and '/dev/video2' in r['devices'] and '/dev/media1' in r['devices']]
assert active, 'No actual decoder FD and library evidence in RDD process'
assert all(r['seccomp']=='2' and int(r['filters'])>0 and r['no_new_privs']=='1' for r in active), 'RDD seccomp or no_new_privs missing'
assert all(not {'/dev/media0','/dev/video1'}.intersection(r['devices']) for r in records), 'RDD camera handle observed'
pids={r['pid'] for r in active}
log=(d/'physical-firefox.log').read_text(errors='replace')
hardware=[line for line in log.splitlines() if 'IsHardwareAccelerated=true' in line and any(f'RDD {p}:' in line for p in pids)]
assert hardware, 'Missing RDD hardware decoder confirmation'
assert any('/dev/media0' in line and 'denied' in line and any(re.search(r'\bpid='+str(p)+r'\b',line) for p in pids) for line in log.splitlines()), 'No explicit camera media-controller denial observed'
p=json.loads((d/'playback-summary.json').read_text())
assert p['browser_exit']==0, p
assert len(p['results'])==4
for x in p['results']:
    a,b=x['start'],x['end']
    frames=b['frames']-a['frames']; drops=b['dropped']-a['dropped']
    assert frames>10 and 0<=drops<=frames
    assert any(a['observed_monotonic']<=r['monotonic']<=b['observed_monotonic'] for r in active), 'No RDD device evidence during playback stage'
    print(f'{b["height"]}p fullscreen={b["fullscreen"]}: {frames} frames, {drops} dropped')
print('RDD_SECURE_HARDWARE_SCOPED_PASS',json.dumps({'rdd_pids':sorted(pids),'active_samples':len(active),'hardware_initializations':len(hardware),'camera_media_denial_observed':True,'camera_video_fd_absent':True}))
