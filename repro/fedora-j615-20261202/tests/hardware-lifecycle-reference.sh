#!/bin/bash
set -euo pipefail
P=/home/workhorse/Projects/m3-gpu
D=$P/build/m3-hardware-lifetime-20261202
C=/var/lib/hostfabric/m3-fedora-firstboot-20261201
X=$P/build/zink-rp-clean-20261202/combined-prefix
boot=$(cat /proc/sys/kernel/random/boot_id)
R=$D/$boot
install -d -m 0755 "$R"
exec > >(tee -a "$R/runner.log") 2>&1
stage=admission
trap 'rc=$?; if [[ $stage != complete && $rc == 0 ]]; then rc=125; fi; echo "EXIT $rc STAGE $stage" >> "$R/terminal.txt"; sync; if ((rc)); then systemctl --no-block start m3-fedora-firstboot-return.service || true; fi' EXIT
trap 'exit 143' TERM
test "$(uname -r)" = 7.3.4-m3-fedora734-port-probe
test "$(cat /sys/class/power_supply/macsmc-ac/online)" = 1
for i in $(seq 1 210); do
 if systemctl is-active --quiet m3-gpu-session-guard.service && test -s /run/m3-gpu-session-guard/ready.json; then break; fi
 sleep 1
done
systemctl is-active --quiet m3-gpu-session-guard.service
python3 - "$boot" <<'PY'
import json,sys
r=json.load(open('/run/m3-gpu-session-guard/ready.json'));assert r['boot_id']==sys.argv[1]
PY
sha256sum -c "$P/build/zink-rp-clean-20261202/combined.sha256"
E=(runuser -u workhorse -- env XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-1 QT_QPA_PLATFORM=wayland)
G=(LD_LIBRARY_PATH="$X/lib" LIBGL_DRIVERS_PATH="$X/lib/dri" GBM_BACKENDS_PATH="$X/lib/gbm" __EGL_VENDOR_LIBRARY_FILENAMES="$X/share/glvnd/egl_vendor.d/50_mesa.json" VK_DRIVER_FILES="$X/share/vulkan/icd.d/asahi_icd.aarch64.json" MESA_LOADER_DRIVER_OVERRIDE=zink)
render(){ "${E[@]}" timeout 5 qdbus-qt6 org.kde.KWin /KWin supportInformation | grep 'OpenGL renderer string:'; }
check(){ test "$(cat /proc/sys/kernel/random/boot_id)" = "$boot"; systemctl is-active --quiet m3-gpu-session-guard.service; test "$(cat /sys/class/power_supply/macsmc-ac/online)" = 1; render | grep -i 'Apple M3'; }
start_stage(){ stage=$1; S=$R/$stage; install -d -o workhorse -g workhorse -m 0755 "$S"; check > "$S/renderer-before.txt"; cursor=$(journalctl -k -b -n1 --show-cursor --no-pager | sed -n 's/^-- cursor: //p'); test -n "$cursor"; date -u '+%Y-%m-%d %H:%M:%S' > "$S/start.txt"; echo "START $stage"; }
finish_stage(){ for i in $(seq 1 4); do date -u '+%FT%TZ'; check; sleep 5; done > "$S/postclose.log"; journalctl -k -b --after-cursor="$cursor" -q --no-pager > "$S/kernel.log"; journalctl -b -q --since "$(cat "$S/start.txt")" --no-pager | grep -Ei 'VK_ERROR_DEVICE_LOST|M3 submit rejected|IOCTL: submit failed|RECOVERY REQUEST|Assertion.*check_rp' > "$S/faults.log" || test $? = 1; test ! -s "$S/faults.log"; python3 - "$S/kernel.log" <<'PY'
import runpy,sys,pathlib
f=runpy.run_path('/var/lib/hostfabric/m3-fedora-firstboot-20261201/session-guard.py')['fatal_lines']; assert not f(pathlib.Path(sys.argv[1]).read_text())
PY
check > "$S/renderer-after.txt"; echo CANDIDATE_VERIFIED > "$S/result.txt"; echo "PASS $stage"; sync; }
check
for pid in $(pgrep -x kwin_wayland); do grep -E 'libgallium|libvulkan_asahi' /proc/$pid/maps | awk '{print $NF}' | sort -u; done > "$R/kwin-maps.txt"
grep -q 'mesa-glvnd-prefix/lib/libvulkan_asahi' "$R/kwin-maps.txt"
# Clean repeat: no ioctl trace library mapped into KWin.
for pid in $(pgrep -x kwin_wayland); do if grep -q 'm3-vmtrace.so' /proc/$pid/maps; then exit 1; fi; done
cat /sys/module/asahi/parameters/m3_pipeline_depth > "$R/pipeline-depth.txt"
test "$(cat "$R/pipeline-depth.txt")" = 0
start_stage window
install -o workhorse -g workhorse -m 0644 "$P/build/m3-compositor-controls-20261202/window-churn.py" "$S/"
"${E[@]}" timeout -k 3 45 python3 "$S/window-churn.py" > "$S/run.log" 2>&1
python3 - "$S" <<'PY'
import json,sys,pathlib
e=[json.loads(x) for x in (pathlib.Path(sys.argv[1])/'window-events.jsonl').read_text().splitlines()]; assert e[-1]['event']=='COMPLETE' and e[-1]['windows_created']==24 and e[-1]['rounds']==12
PY
finish_stage
start_stage gl
install -o workhorse -g workhorse -m 0644 "$P/build/m3-compositor-controls-20261202/gl-churn/gl-churn.py" "$S/"
"${E[@]}" "${G[@]}" timeout -k 3 65 python3 "$S/gl-churn.py" > "$S/run.log" 2>&1
python3 - "$S" <<'PY'
import json,sys,pathlib
s=json.load(open(pathlib.Path(sys.argv[1])/'summary.json'));assert s['windows']==12 and not s['errors'] and s['renderers'] and all('Apple M3' in x for x in s['renderers'])
PY
finish_stage
start_stage video
V=$P/build/m3-window-lifetime-regression-20261202
for f in physical-check.py server.py index.html sample.webm sample4k.webm sample1440.webm; do install -o workhorse -g workhorse -m 0644 "$V/$f" "$S/"; done
"${E[@]}" "${G[@]}" LAB_GRAPHICS_MODE=candidate LAB_GRAPHICS_PREFIX="$X" timeout -k 5 150 python3 "$S/physical-check.py" > "$S/run.log" 2>&1
grep -q '^PLAYBACK_AND_CLOSE_COMPLETE' "$S/run.log"
finish_stage
python3 "$V/qualify.py" "$S" --require-renderer 'Apple M3' > "$S/qualification.json"
grep -q PASS_SCOPED "$S/qualification.json"
start_stage external-memory
Q=$P/build/cts-1.4.7.1/out/external/vulkancts/modules/vulkan
install -o workhorse -g workhorse -m 0644 "$P/build/m3-compositor-controls-20261202/external-memory.cases" "$S/"
(
 cd "$Q"
 "${E[@]}" "${G[@]}" timeout -k 5 110 ./deqp-vk --deqp-caselist-file="$S/external-memory.cases" --deqp-log-filename="$S/external-memory.qpa" --deqp-log-images=disable --deqp-log-shader-sources=disable > "$S/run.log" 2>&1
)
python3 "$P/build/m3-compositor-controls-20261202/summarize-qpa.py" "$S" > "$S/summary.json"
python3 - "$S" <<'PYC'
import sys,json,pathlib
r=json.loads((pathlib.Path(sys.argv[1])/'summary.json').read_text())['external-memory']
assert r['completed']==r['expected']==45 and not r['missing'] and not r['unexpected'] and not r['duplicates'] and not r['nonpass'] and r['results'].get('Pass',0)>0,r
PYC
finish_stage
stage=complete
echo HARDWARE_SCOPED_PASS > "$R/result.txt"
