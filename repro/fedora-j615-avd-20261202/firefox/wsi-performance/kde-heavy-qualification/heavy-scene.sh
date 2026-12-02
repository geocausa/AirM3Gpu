#!/bin/bash
set -euo pipefail
Q=$1; D=/opt/m3-gpu-lab-161-wsi2/mesa/lib
U=(runuser -u workhorse -- env XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-1)
"${U[@]}" timeout 8 kscreen-doctor --dpms on
cookie=$("${U[@]}" qdbus-qt6 org.freedesktop.ScreenSaver /ScreenSaver org.freedesktop.ScreenSaver.Inhibit "M3 heavy-scene profile" "Bounded GPU benchmark")
pid=
cleanup(){ if [ -n "$pid" ]; then kill -TERM -- "-$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi; "${U[@]}" qdbus-qt6 org.freedesktop.ScreenSaver /ScreenSaver org.freedesktop.ScreenSaver.UnInhibit "$cookie" >/dev/null 2>&1 || true; }
trap cleanup EXIT
cursor=$(journalctl -k -b -n1 --show-cursor --no-pager | sed -n 's/^-- cursor: //p')
bench(){
 local tag=$1 size=$2;shift 2
 printf 'START %s %s\n' "$tag" "$(date -Is)" >> "$Q/stages.log"
 setsid "${U[@]}" env LD_LIBRARY_PATH="$D" LIBGL_DRIVERS_PATH="$D/dri" GBM_BACKENDS_PATH="$D/gbm" __EGL_VENDOR_LIBRARY_FILENAMES="$D/50_mesa.json" VK_DRIVER_FILES="$D/asahi_icd.aarch64.json" MESA_LOADER_DRIVER_OVERRIDE=zink LC_ALL=C timeout -k 3 32 /usr/bin/time -f 'TIME wall=%e user=%U sys=%S maxrss=%M' glmark2-wayland --size "$size" --results fps:cpu "$@" > "$Q/$tag.log" 2>&1 & pid=$!
 local invalid=0 valid=0 mapped=0
 while kill -0 "$pid" 2>/dev/null; do
  if ((mapped==0)); then
   for p in $(pgrep -x glmark2-wayland || true); do
    if grep -F "$D/libgallium-26.3.0-devel.so" "/proc/$p/maps" > "$Q/$tag.maps" 2>/dev/null; then mapped=1; fi
   done
  fi
  temp=0
  for z in /sys/class/thermal/thermal_zone*; do
   case "$(cat "$z/type" 2>/dev/null)" in *die*|apple_pmp_hotspot) t=$(cat "$z/temp" 2>/dev/null || echo 0); if [[ "$t" =~ ^[0-9]+$ ]] && ((t>temp&&t<125000)); then temp=$t; fi;; esac
  done
  printf '%s %s %s\n' "$(date -Is)" "$tag" "$temp" >> "$Q/health.log"
  if ((temp>=10000)); then invalid=0;valid=$((valid+1)); else invalid=$((invalid+1)); fi
  if ! systemctl is-active --quiet m3-gpu-session-guard || [ "$(cat /sys/class/power_supply/macsmc-ac/online)" != 1 ] || ((temp>=75000||invalid>=12)); then echo "BENCHMARK_GUARD_STOP $tag" >&2; return 1; fi
  sleep 1
 done
 wait "$pid"; pid=; test "$valid" -gt 0; test "$mapped" = 1
 grep -q 'Apple M3' "$Q/$tag.log"
 grep -E 'FPS:|Score:|TIME ' "$Q/$tag.log"
 printf 'END %s %s\n' "$tag" "$(date -Is)" >> "$Q/stages.log"
 if journalctl -k -b --after-cursor="$cursor" --no-pager | grep -Ei 'UBSAN|GPU.*fault|DART.*fault'; then return 1; fi
}
scenes=(-b terrain:duration=4 -b terrain:bloom=false:duration=4 -b terrain:tilt-shift=false:duration=4 -b terrain:bloom=false:tilt-shift=false:duration=4)
bench off1080 1920x1080 --off-screen=3 "${scenes[@]}"
bench off540 960x540 --off-screen=3 "${scenes[@]}"
bench off1620 2880x1620 --off-screen=3 "${scenes[@]}"
bench window1080 1920x1080 "${scenes[@]}"
journalctl -k -b --after-cursor="$cursor" --no-pager > "$Q/kernel.log"
echo HEAVY_SCENE_MATRIX_PASS
