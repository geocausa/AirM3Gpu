#!/bin/bash
set -euo pipefail
D=/var/lib/hostfabric/m3-fedora-firstboot-20261201
P=/home/workhorse/Projects/m3-gpu
R="$P/logs/kde-glvnd-20261201/trial-$(cat /proc/sys/kernel/random/boot_id)"
/bin/bash "$D/wsi2-boot-stage/new/kde8-collect.sh"
grep -q '^PASS: cap8 KDE hardware/pixel/concurrent workload' "$R/collector.log"
# Start the guarded session only after full original admission. The guard itself
# cancels the admission timer after stock assets and watchdog are verified.
systemctl start m3-gpu-session-guard.service
for i in $(seq 1 30); do
  systemctl is-active --quiet m3-gpu-session-guard.service || exit 11
  if test -s /run/m3-gpu-session-guard/ready.json; then
    python3 - <<'CHECK'
import json,os,pathlib
p=pathlib.Path('/run/m3-gpu-session-guard/ready.json')
r=json.loads(p.read_text())
assert p.stat().st_uid==0 and p.stat().st_mode & 0o077==0
assert r['boot_id']==pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip()
assert r['mode']==pathlib.Path('/var/lib/hostfabric/m3-fedora-firstboot-20261201/session-mode').read_text().strip()
os.kill(r['pid'],0)
assert pathlib.Path('/sys/class/watchdog/watchdog0/state').read_text().strip()=='active'
CHECK
    if systemctl is-active --quiet m3-fedora-firstboot-return.timer; then exit 12; fi
    echo 'PASS: current-boot guarded session readiness'
    exit 0
  fi
  sleep 1
done
exit 13
