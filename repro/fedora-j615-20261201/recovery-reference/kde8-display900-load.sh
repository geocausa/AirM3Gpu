#!/bin/bash
set -euo pipefail
R=$1; W=$2
P=/home/workhorse/Projects/m3-gpu
B=$P/build/mesa-glvnd-prefix
L=$P/logs/kde-glvnd-20261201
U=(runuser -u workhorse -g render -G video -- env VK_DRIVER_FILES="$B/share/vulkan/icd.d/asahi_icd.aarch64.json" LD_LIBRARY_PATH="$B/lib")
E=(runuser -u workhorse -- env XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY="$W" LD_LIBRARY_PATH="$B/lib" LIBGL_DRIVERS_PATH="$B/lib/dri" GBM_BACKENDS_PATH="$B/lib/gbm" __EGL_VENDOR_LIBRARY_FILENAMES="$B/share/glvnd/egl_vendor.d/50_mesa.json" VK_DRIVER_FILES="$B/share/vulkan/icd.d/asahi_icd.aarch64.json" MESA_LOADER_DRIVER_OVERRIDE=zink QSG_RHI_BACKEND=opengl QT_QPA_PLATFORM=wayland)
"${E[@]}" QSG_INFO=1 timeout -k 2 1120 python3 "$L/client/pattern-display900.py" >"$R/pattern-long.log" 2>&1 &
client=$!
pid=
trap 'if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; fi; kill "$client" 2>/dev/null || true' EXIT
# Wait for the actual policy activation (PowerDevil delays it).
for i in $(seq 1 15); do
  kill -0 "$client"
  if grep -Eq '^FRAME [0-9.]+ [1-9][0-9]* inhibit=1$' "$R/pattern-long.log"; then break; fi
  sleep 1
done
grep -Eq '^FRAME [0-9.]+ [1-9][0-9]* inhibit=1$' "$R/pattern-long.log"
echo "PASS: active display and sleep inhibition"
displaycheck(){
  python3 "$D/check-display900.py" "$R" "$1"
}
D=/var/lib/hostfabric/m3-fedora-firstboot-20261201
displaycheck initial
cursor=$(journalctl -k -b -n1 --show-cursor --no-pager | sed -n "s/^-- cursor: //p")
test -n "$cursor"
# All three segments run in a single supervised worker; the parent samples
# temperature and checks desktop/AC continuously, including segment boundaries.
(
  for segment in 1 2 3; do
    echo "START segment $segment $(date -Ins)"
    cursor=$(journalctl -k -b -n1 --show-cursor --no-pager | sed -n 's/^-- cursor: //p')
    test -n "$cursor"
    cd "$P/build/fedora-firstboot-20261201/thermal-probe"
    timeout -k 2 312 "${U[@]}" ./probe 300 20 >"$R/segment-$segment-probe.log" 2>&1
    cat "$R/segment-$segment-probe.log"
    python3 - "$R/segment-$segment-probe.log" <<'CHECK'
import re,sys
s=open(sys.argv[1]).read()
m=re.search(r'elapsed=([0-9.]+) rounds=([0-9]+)',s)
assert m and float(m[1])>=300 and int(m[2])>0 and 'finite=1' in s
CHECK
    journalctl -k -b --after-cursor="$cursor" --no-pager >"$R/segment-$segment-kernel.log"
    grep -Eq 'firmware actual 8 current 8|firmware peak state 8' "$R/segment-$segment-kernel.log"
    cd "$P/build/fedora-firstboot-20261201"
    timeout -k 2 15 "${U[@]}" ./smoke >"$R/segment-$segment-compute.log" 2>&1
    timeout -k 2 15 "${U[@]}" ./render >"$R/segment-$segment-render.log" 2>&1
    grep 'wrong=0' "$R/segment-$segment-compute.log"
    grep 'wrong=0' "$R/segment-$segment-render.log"
    timeout 5 "${E[@]}" qdbus-qt6 org.kde.KWin /KWin supportInformation >"$R/segment-$segment-kwin.txt"
    grep -Eiq 'OpenGL renderer string:.*(Apple M3|M3 \()' "$R/segment-$segment-kwin.txt"
    echo "PASS segment $segment $(date -Ins)"
    sync
  done
) >"$R/segments.log" 2>&1 &
pid=$!
trap 'kill "$pid" "$client" 2>/dev/null || true' EXIT
start=$SECONDS; last_valid=$SECONDS; last_display=$SECONDS
while kill -0 "$pid" 2>/dev/null; do
  valid=0
  if [[ "$(cat /sys/class/power_supply/macsmc-ac/online)" != 1 ]]; then
    echo AC_ABORT; systemctl --no-block start m3-fedora-firstboot-return.service; exit 6
  fi
  for z in /sys/class/thermal/thermal_zone*; do
    n=$(cat "$z/type"); t=$(cat "$z/temp")
    printf '%s %s %s\n' "$(date +%T.%3N)" "$n" "$t" >>"$R/concurrent-thermal.log"
    if [[ "$n" == *die* || "$n" == apple_pmp_hotspot ]] && [[ "$t" =~ ^-?[0-9]+$ ]]; then
      if (( t >= 75000 )); then echo THERMAL_ABORT; systemctl --no-block start m3-fedora-firstboot-return.service; exit 3; fi
      if (( t >= 10000 && t < 75000 )); then valid=1; fi
    fi
  done
  if (( valid )); then last_valid=$SECONDS; fi
  if (( SECONDS-start > 8 && SECONDS-last_valid > 5 )); then
    echo SENSOR_ABORT; systemctl --no-block start m3-fedora-firstboot-return.service; exit 4
  fi
  kill -0 "$client" || { echo CLIENT_ABORT; exit 5; }
  if (( SECONDS-last_display >= 10 )); then
    displaycheck periodic || { echo DISPLAY_ABORT; systemctl --no-block start m3-fedora-firstboot-return.service; exit 7; }
    last_display=$SECONDS
  fi
  sleep .3
done
wait "$pid"
displaycheck final
cat "$R/segments.log"
for segment in 1 2 3; do grep -q "^PASS segment $segment " "$R/segments.log"; done
awk '$2 ~ /die|apple_pmp_hotspot/ && $3>=10000 {if(!n++||$3<min)min=$3;if($3>max)max=$3}END{print "valid samples",n,"min",min,"max",max;exit(n<1000)}' "$R/concurrent-thermal.log"
kill "$client" 2>/dev/null || true
wait "$client" 2>/dev/null || true
trap - EXIT
journalctl -k -b --after-cursor="$cursor" --no-pager >"$R/concurrent-dmesg.log"
grep -E 'M3: thermal: (runtime cap|SoC die|no SoC die)|performance state after a job' "$R/concurrent-dmesg.log" >"$R/concurrent-states.log"
grep -Eq 'firmware actual 8 current 8|firmware peak state 8' "$R/concurrent-states.log"
if grep -Ei 'IOMFB: power on -> off|dcp_poweroff\(\) done' "$R/concurrent-dmesg.log"; then echo "FAIL: display powered off during workload"; exit 7; fi
grep -q '^PASS final ' "$R/display-checks.log"
timeout 5 "${E[@]}" qdbus-qt6 org.kde.KWin /KWin supportInformation >"$R/kwin-after.txt"
grep -Eiq 'OpenGL renderer string:.*(Apple M3|M3 \()' "$R/kwin-after.txt"
# Recheck deterministic GPU correctness after sustained load.
cd "$P/build/fedora-firstboot-20261201"
timeout -k 2 15 "${U[@]}" ./smoke >"$R/compute-after.log" 2>&1
timeout -k 2 15 "${U[@]}" ./render >"$R/render-after.log" 2>&1
grep 'wrong=0' "$R/compute-after.log"
grep 'wrong=0' "$R/render-after.log"
echo "PASS: 900s display-on segmented concurrent animated KDE client and native Vulkan compute"
