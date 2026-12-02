#!/bin/bash
set -euo pipefail
Q=$1; K=$2; C=$3; T=$4; R=$5
export XDG_CONFIG_HOME="$Q/config" XDG_CACHE_HOME="$Q/cache" XDG_DATA_HOME="$Q/data" XDG_STATE_HOME="$Q/state"
mkdir -p "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME" "$XDG_DATA_HOME" "$XDG_STATE_HOME"
unset SESSION_MANAGER DISPLAY WAYLAND_SOCKET DBUS_SESSION_BUS_ADDRESS DBUS_STARTER_ADDRESS DBUS_STARTER_BUS_TYPE LD_PRELOAD
bp=; kp=
cleanup(){ if [ -n "$kp" ]; then kill -TERM "$kp" 2>/dev/null || true; wait "$kp" 2>/dev/null || true; fi; if [ -n "$bp" ]; then kill -TERM "$bp" 2>/dev/null || true; wait "$bp" 2>/dev/null || true; fi; }
trap cleanup EXIT
"$R/tools/usr/bin/dbus-daemon" --nofork --config-file="$R/private-bus.conf" --print-address=1 > "$Q/bus-address.txt" 2>"$Q/bus.log" & bp=$!
for i in $(seq 1 40); do test ! -s "$Q/bus-address.txt" || break; kill -0 "$bp"; sleep .1; done
export DBUS_SESSION_BUS_ADDRESS=$(head -1 "$Q/bus-address.txt")
test -n "$DBUS_SESSION_BUS_ADDRESS"; test "$DBUS_SESSION_BUS_ADDRESS" != unix:path=/run/user/1000/bus
graphics(){ export LD_LIBRARY_PATH="$1" LIBGL_DRIVERS_PATH="$1/dri" GBM_BACKENDS_PATH="$1/gbm" __EGL_VENDOR_LIBRARY_FILENAMES="$1/50_mesa.json" VK_DRIVER_FILES="$1/asahi_icd.aarch64.json" MESA_LOADER_DRIVER_OVERRIDE=zink QSG_RHI_BACKEND=opengl QT_QPA_PLATFORM=wayland; }
graphics "$K"
export WAYLAND_DISPLAY=wayland-1
test ! -e "$XDG_RUNTIME_DIR/m3-nested-20261202"
/usr/local/libexec/m3-gpu-lab/kwin_wayland --wayland-display wayland-1 --socket m3-nested-20261202 --width 1280 --height 720 --no-lockscreen --no-global-shortcuts --no-kactivities > "$Q/kwin.log" 2>&1 & kp=$!
for i in $(seq 1 40); do
 kill -0 "$kp"
 if test -S "$XDG_RUNTIME_DIR/m3-nested-20261202" && qdbus-qt6 org.kde.KWin /KWin supportInformation > "$Q/support.txt" 2>/dev/null; then break; fi
 sleep .25
done
grep -qi 'OpenGL renderer string:.*Apple M3' "$Q/support.txt"
grep -F "$K/libgallium-26.3.0-devel.so" "/proc/$kp/maps" > "$Q/compositor-maps.txt"
grep -F "$K/libvulkan_asahi.so" "/proc/$kp/maps" >> "$Q/compositor-maps.txt"
export WAYLAND_DISPLAY=m3-nested-20261202
graphics "$C"
# Keep client driver identical while varying only the nested compositor.
timeout -k 3 18 "$T/egl-cadence" window > "$Q/present.log" 2>"$Q/present.stderr"
grep -E '^RENDERER|^SUMMARY' "$Q/present.log"
timeout -k 3 20 glmark2-wayland --size 960x540 --swap-mode=fifo -b desktop:duration=5 -b terrain:duration=5 > "$Q/heavy.log" 2>&1
grep -E 'GL_RENDERER|FPS:|Score:' "$Q/heavy.log"
timeout -k 3 36 python3 "$Q/gl-churn.py" > "$Q/churn.log" 2>&1
python3 - "$Q/summary.json" <<'PY'
import json,sys
s=json.load(open(sys.argv[1]));assert s['rounds']==6 and s['windows']==12 and not s['errors'] and s['paints']==s['swaps'] and all('Apple M3' in x for x in s['renderers']);print({k:s[k] for k in ('windows','paints','swaps','errors')})
PY
kill -0 "$kp"; qdbus-qt6 org.kde.KWin /KWin supportInformation > "$Q/support-after.txt"
grep -qi 'OpenGL renderer string:.*Apple M3' "$Q/support-after.txt"
echo NESTED_MATRIX_STAGE_PASS
