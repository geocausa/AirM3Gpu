#!/bin/bash
set -u
P=/home/workhorse/Projects/m3-gpu
L=$P/logs/kde-glvnd-20261201
D=/var/lib/hostfabric/m3-fedora-firstboot-20261201
B=$P/build/mesa-glvnd-prefix
R="$L/trial-$(cat /proc/sys/kernel/random/boot_id)"
mkdir -m700 "$R"
exec >"$R/collector.log" 2>&1
date -Ins
uname -r
cat /proc/cmdline
test "$(uname -r)" = 7.3.4-m3-fedora734-port-probe || exit 2
grep -q 'candidate-running-stock-assets-restored' "$D/state.json" || exit 3
test "$(sha256sum /boot/efi/m1n1/boot.bin | cut -d' ' -f1)" = 3781d6d2997bc083512724794d9200052b036c446ad808b51a12fcf7743d879b || exit 4
systemctl is-active m3-fedora-firstboot-return.timer || exit 5
grep -qw asahi.t8122_pstate_cap=8 /proc/cmdline || exit 6
journalctl -k -b --no-pager >"$R/admission.log"
grep -E 'M3 G15G start: armed .*pstate_cap=8( |$)' "$R/admission.log" || exit 7
grep -E 'M3: thermal limit on .*runtime cap 5\.\.=8' "$R/admission.log" || exit 7
U=(runuser -u workhorse -- env XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus)
for i in $(seq 1 35); do
  if timeout 3 "${U[@]}" qdbus-qt6 org.kde.KWin /KWin supportInformation >"$R/kwin.txt" 2>"$R/kwin.err" && grep -q 'OpenGL renderer string' "$R/kwin.txt"; then break; fi
  sleep 1
done
"${U[@]}" systemctl --user show-environment | grep -E '^(LD_LIBRARY_PATH|LIBGL_DRIVERS_PATH|GBM_BACKENDS_PATH|__EGL_VENDOR_LIBRARY_FILENAMES|__GLX_VENDOR_LIBRARY_NAME|VK_DRIVER_FILES|MESA_LOADER_DRIVER_OVERRIDE|QSG_RHI_BACKEND|WAYLAND_DISPLAY|DISPLAY)=' >"$R/user-env.txt"
for pid in $(pgrep -x kwin_wayland) $(pgrep -x plasmashell); do
  grep -E 'libEGL|libGLX|libgbm|libgallium|libvulkan_asahi|libdril|dri_gbm' "/proc/$pid/maps" >"$R/maps-$pid.txt" || true
  tr '\0' '\n' <"/proc/$pid/environ" | grep -E '^(LD_LIBRARY_PATH|LIBGL_DRIVERS_PATH|GBM_BACKENDS_PATH|__EGL_VENDOR_LIBRARY_FILENAMES|__GLX_VENDOR_LIBRARY_NAME|VK_DRIVER_FILES|MESA_LOADER_DRIVER_OVERRIDE|QSG_RHI_BACKEND|WAYLAND_DISPLAY|DISPLAY)=' >"$R/env-$pid.txt"
done
grep -E 'OpenGL (renderer|vendor|version)|Compositing Type|Name: eDP' "$R/kwin.txt"
for s in /sys/kernel/debug/dri/[0-9]*/state; do
  [ -r "$s" ] && grep -E 'plane\[|crtc\[|connector\[|allocated by|format=|modifier=|size=|active=|mode:' "$s" >"$R/drm-$(basename "$(dirname "$s")").txt"
done
ls -l /dev/dri >"$R/dev-dri.txt"
journalctl -b --no-pager -u plasmalogin.service >"$R/login-journal.txt"
journalctl -b --no-pager _COMM=kwin_wayland >"$R/kwin-journal.txt"
if ! grep -Eiq 'OpenGL renderer string:.*(Apple M3|M3 \()' "$R/kwin.txt"; then
  echo "FAIL: KWin hardware renderer not confirmed"
  dmesg >"$R/dmesg.txt"
  exit 8
fi
echo "PASS: KWin hardware renderer"
W=$("${U[@]}" systemctl --user show-environment | sed -n 's/^WAYLAND_DISPLAY=//p' | head -1)
[ -n "$W" ] || W=wayland-1
E=("${U[@]}" WAYLAND_DISPLAY="$W" LD_LIBRARY_PATH="$B/lib" LIBGL_DRIVERS_PATH="$B/lib/dri" GBM_BACKENDS_PATH="$B/lib/gbm" __EGL_VENDOR_LIBRARY_FILENAMES="$B/share/glvnd/egl_vendor.d/50_mesa.json" __GLX_VENDOR_LIBRARY_NAME=mesa VK_DRIVER_FILES="$B/share/vulkan/icd.d/asahi_icd.aarch64.json" MESA_LOADER_DRIVER_OVERRIDE=zink QSG_RHI_BACKEND=opengl QT_QPA_PLATFORM=wayland)
timeout 12 "${E[@]}" eglinfo -B >"$R/eglinfo.txt" 2>&1 || true
# User client only; run bounded pattern and screenshot its active window, retain counts only.
"${E[@]}" QSG_INFO=1 timeout 28 python3 "$L/client/pattern-fullscreen.py" >"$R/pattern.log" 2>&1 &
client=$!
sleep 5
shot="$L/client/pattern.png"
rm -f "$shot"
trap 'rm -f "$shot"; kill "$client" 2>/dev/null || true' EXIT
timeout 12 "${E[@]}" spectacle -b -f -n -o "$shot" >"$R/spectacle.log" 2>&1 || true
if [ -f "$shot" ]; then
 python3 - "$shot" <<'PY' >"$R/pixels.txt"
from PIL import Image
from collections import Counter
import sys
im=Image.open(sys.argv[1]).convert("RGB")
cs=Counter(im.getdata())
print("size",im.size)
passed=im.size==(2880,1800)
for target in [(224,16,32),(16,208,48),(32,64,224),(224,208,32)]:
 n=sum(c for rgb,c in cs.items() if max(abs(a-b) for a,b in zip(rgb,target))<=12)
 print(target,n)
 passed &= n>30000
print("PASS" if passed else "FAIL")
PY
 rm -f "$shot"
 cat "$R/pixels.txt"
fi
kill "$client" 2>/dev/null || true
wait "$client" 2>/dev/null || true
trap - EXIT
grep -qx PASS "$R/pixels.txt" || { echo "FAIL: pixel test"; exit 9; }
grep -q 'mesa-glvnd-prefix/lib/libvulkan_asahi' "$R"/maps-*.txt || { echo "FAIL: private Vulkan mapping"; exit 9; }
active=$(systemctl show m3-fedora-firstboot-return.timer -p ActiveEnterTimestampMonotonic --value)
now=$(python3 -c 'import time; print(int(time.monotonic()*1000000))')
[[ "$active" =~ ^[0-9]+$ ]] && (( active > 0 && now-active < 130000000 )) || { echo "NOT QUALIFIED: insufficient timer budget"; exit 10; }
systemctl is-active m3-fedora-firstboot-return.timer || exit 10
systemctl show m3-fedora-firstboot-return.timer -p TimersMonotonic | grep -q 'OnActiveUSec=20min' || exit 10
deadline=$(systemctl show m3-fedora-firstboot-return.timer -p NextElapseUSecMonotonic --value)
printf 'return timer: %s\n' "$deadline"
/bin/bash "$D/kde8-display900-load.sh" "$R" "$W" || exit $?
journalctl -k -b --no-pager >"$R/dmesg.txt"
date -Ins
echo "PASS: cap8 KDE hardware/pixel/900s display-on segmented endurance workload"
sync
