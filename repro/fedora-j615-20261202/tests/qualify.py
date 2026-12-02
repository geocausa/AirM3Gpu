#!/usr/bin/env python3
import argparse, json, pathlib, re
p=argparse.ArgumentParser();p.add_argument('run_dir',type=pathlib.Path);p.add_argument('--kernel',type=pathlib.Path);p.add_argument('--recovery',type=pathlib.Path);p.add_argument('--require-renderer',default='llvmpipe');a=p.parse_args();d=a.run_dir
read=lambda q:q.read_text() if q.is_file() else ''
run=read(d/'run.log'); kernel=read(a.kernel or d/'kernel.log'); recovery=read(a.recovery or d/'recovery.log'); post=read(d/'postclose.log')
fatal=re.compile(r'job-faulted|M3 fault render|GPU work of a client failed|VK_ERROR_DEVICE_LOST|IOCTL: submit failed|M3 submit rejected|GPU.*(?:fault|fatal|panic)|DART.*(?:fault|fatal)|RECOVERY REQUEST',re.I)
faults=[line for line in (kernel+'\n'+recovery).splitlines() if fatal.search(line)]
checks={ 'playback_and_close': 'PLAYBACK_AND_CLOSE_COMPLETE' in run, 'summary':(d/'physical-summary.json').is_file(), 'kernel_log_present':(a.kernel or d/'kernel.log').is_file(), 'postclose_renderer_checks':sum(a.require_renderer in line for line in post.splitlines())>=4, 'terminal_result':read(d/'result.txt').strip() in ('STOCK_BASELINE_PASS','CANDIDATE_VERIFIED') }
result='FAIL_GPU_FAULT' if faults else ('PASS_SCOPED' if all(checks.values()) else 'INCOMPLETE')
print(json.dumps(dict(result=result,checks=checks,fault_count=len(faults),first_fault=faults[0] if faults else None),indent=2))
