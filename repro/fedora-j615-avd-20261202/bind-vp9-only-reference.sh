#!/bin/bash
# Candidate-only lab operation. Do not install firmware in the global search path.
set -euo pipefail
test "$(uname -r)" = 7.3.4-m3-fedora734-port-probe
grep -qw 'asahi.t8122_pstate_cap=8' /proc/cmdline
test "$(cat /sys/class/power_supply/macsmc-ac/online)" = 1
systemctl is-active --quiet m3-gpu-session-guard.service
python3 - <<'PY'
import pathlib,json
r=json.loads(pathlib.Path('/run/m3-gpu-session-guard/ready.json').read_text())
assert r['boot_id']==pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip()
PY
exec 9>/run/lock/m3-avd-lab.lock
flock -n 9
D=/sys/bus/platform/devices/289070000.video-codec
T=/var/lib/hostfabric/m3-avd-test-20261202
param=/sys/module/firmware_class/parameters/path
echo '52e09a4d96bd36bd569baffa0bceafdeefd2bc454a90f240c38bddf155a6632e  /var/lib/hostfabric/m3-avd-test-20261202/apple/avd-fw-v4-t0.bin' | sha256sum -c -
if ! test -e "$D/driver"; then
  test -z "$(cat "$param")"
  test -e /sys/bus/platform/drivers/avd/bind
  trap 'printf "\n" > "$param"' EXIT
  printf '%s\n' "$T" > "$param"
  printf '%s\n' 289070000.video-codec > /sys/bus/platform/drivers/avd/bind
  printf '\n' > "$param"
  trap - EXIT
fi
test "$(basename "$(readlink "$D/driver")")" = avd
V=$(for f in /sys/class/video4linux/video*; do test "$(readlink -f "$f/device")" = "$(readlink -f "$D")" && echo "/dev/${f##*/}" || true; done)
test -n "$V"
formats=$(v4l2-ctl -d "$V" --list-formats-out)
printf '%s\n' "$formats"
grep -q VP9F <<< "$formats"
! grep -q AV1F <<< "$formats"
echo VP9_ONLY_ADMITTED
