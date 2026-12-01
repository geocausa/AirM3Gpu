#!/bin/bash
set -euo pipefail
R=$1; W=$2
P=/home/workhorse/Projects/m3-gpu
B=$P/build/mesa-glvnd-prefix
L=$P/logs/kde-glvnd-20261201
U=(runuser -u workhorse -g render -G video -- env VK_DRIVER_FILES="$B/share/vulkan/icd.d/asahi_icd.aarch64.json" LD_LIBRARY_PATH="$B/lib")
E=(runuser -u workhorse -- env XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY="$W" LD_LIBRARY_PATH="$B/lib" LIBGL_DRIVERS_PATH="$B/lib/dri" GBM_BACKENDS_PATH="$B/lib/gbm" __EGL_VENDOR_LIBRARY_FILENAMES="$B/share/glvnd/egl_vendor.d/50_mesa.json" __GLX_VENDOR_LIBRARY_NAME=mesa VK_DRIVER_FILES="$B/share/vulkan/icd.d/asahi_icd.aarch64.json" MESA_LOADER_DRIVER_OVERRIDE=zink QT_QPA_PLATFORM=wayland)
"${E[@]}" timeout -k 2 355 python3 "$L/client/bench-inhibit.py" >"$R/bench-inhibit.log" 2>&1 &
client=$!
pid=
trap 'if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; fi; kill "$client" 2>/dev/null || true' EXIT
for i in $(seq 1 15); do
  kill -0 "$client"
  if grep -Eq '^INHIBIT [0-9.]+ 1$' "$R/bench-inhibit.log"; then break; fi
  sleep 1
done
grep -Eq '^INHIBIT [0-9.]+ 1$' "$R/bench-inhibit.log"
cursor=$(journalctl -k -b -n1 --show-cursor --no-pager | sed -n 's/^-- cursor: //p')
test -n "$cursor"
(
  vk=( -b vertex:duration=5 -b texture:duration=5 -b shading:shading=phong:duration=5 -b effect2d:duration=5 -b desktop:duration=5 -b cube:duration=5 -b clear:duration=5 )
  gl=( -b build:duration=5 -b texture:duration=5 -b shading:duration=5 -b bump:duration=5 -b desktop:duration=5 -b terrain:duration=5 )
  run(){
    name=$1; kind=$2; shift 2
    echo "START $name $(date -Ins)"
    printf '%q ' "$@" >"$R/$name.command"; echo >>"$R/$name.command"
    c=$(journalctl -k -b -n1 --show-cursor --no-pager | sed -n 's/^-- cursor: //p')
    test -n "$c"
    timeout -k 2 70 "${E[@]}" stdbuf -oL -eL "$@" >"$R/$name.log" 2>&1
    cat "$R/$name.log"
    if [[ $kind == vk ]]; then
      grep -Ei 'Apple M3' "$R/$name.log"
      grep -Ei 'vkmark Score: *[1-9][0-9]*' "$R/$name.log"
      test "$(grep -c 'FPS:' "$R/$name.log")" -eq 7
    else
      grep -Ei 'GL_RENDERER:.*Apple M3' "$R/$name.log"
      grep -Ei 'glmark2 Score: *[1-9][0-9]*' "$R/$name.log"
      test "$(grep -c 'FPS:' "$R/$name.log")" -eq 6
    fi
    journalctl -k -b --after-cursor="$c" --no-pager >"$R/$name.kernel.log"
    # Light graphics workloads need not request the highest firmware state.
    # Record dynamic state evidence; retain the thermal governor and cap8 admission.
    grep -E 'firmware actual [0-9]+ current [0-9]+|firmware peak state [0-9]+' "$R/$name.kernel.log" >"$R/$name.states.log"
    cat "$R/$name.states.log"
    echo "PASS $name $(date -Ins)"
    sync
  }
  run vk-800 vk vkmark --winsys wayland --present-mode mailbox --size 800x600 "${vk[@]}"
  run vk-1080 vk vkmark --winsys wayland --present-mode mailbox --size 1920x1080 "${vk[@]}"
  run gl-800 gl glmark2-wayland --size 800x600 "${gl[@]}"
  run gl-1080 gl glmark2-wayland --size 1920x1080 "${gl[@]}"
  run gl-offscreen-1080 gl glmark2-wayland --size 1920x1080 --off-screen "${gl[@]}"
) >"$R/benchmarks.log" 2>&1 &
pid=$!
start=$SECONDS; last_valid=$SECONDS; last_display=$SECONDS
while kill -0 "$pid" 2>/dev/null; do
  valid=0
  [[ "$(cat /sys/class/power_supply/macsmc-ac/online)" == 1 ]] || { echo AC_ABORT; exit 6; }
  for z in /sys/class/thermal/thermal_zone*; do
    n=$(cat "$z/type"); t=$(cat "$z/temp")
    printf '%s %s %s\n' "$(date +%T.%3N)" "$n" "$t" >>"$R/concurrent-thermal.log"
    if [[ "$n" == *die* || "$n" == apple_pmp_hotspot ]] && [[ "$t" =~ ^-?[0-9]+$ ]]; then
      (( t < 75000 )) || { echo THERMAL_ABORT; exit 3; }
      if (( t >= 10000 )); then valid=1; fi
    fi
  done
  if (( valid )); then last_valid=$SECONDS; fi
  if (( SECONDS-start > 8 && SECONDS-last_valid > 5 )); then echo SENSOR_ABORT; exit 4; fi
  kill -0 "$client"
  if (( SECONDS-last_display >= 5 )); then
    python3 - "$R" <<'PY'
import pathlib,glob,time,re,sys
r=pathlib.Path(sys.argv[1])
s=(r/'bench-inhibit.log').read_text()
m=re.findall(r'^INHIBIT ([0-9.]+) ([01])$',s,re.M)
assert m and m[-1][1]=='1' and 0<=time.monotonic()-float(m[-1][0])<8
cs=glob.glob('/sys/class/drm/card*-eDP-*')
assert len(cs)==1
c=pathlib.Path(cs[0]); assert (c/'dpms').read_text().strip()=='On' and (c/'enabled').read_text().strip()=='enabled'
assert int(pathlib.Path('/sys/class/backlight/apple-panel-bl/actual_brightness').read_text())>0
with (r/'bench-display.log').open('a') as f: print(time.monotonic(),'PASS DPMS On',file=f)
PY
    for p in $(pgrep -x vkmark || :) $(pgrep -x glmark2-wayland || :); do
      grep -E 'libvulkan_asahi|libgallium|libEGL_mesa|libGLX_mesa' "/proc/$p/maps" >>"$R/bench-maps-$p.txt" 2>/dev/null || :
    done
    last_display=$SECONDS
  fi
  sleep .3
done
wait "$pid"
cat "$R/benchmarks.log"
for n in vk-800 vk-1080 gl-800 gl-1080 gl-offscreen-1080; do grep -q "^PASS $n " "$R/benchmarks.log"; done
grep -q 'mesa-glvnd-prefix/lib/libvulkan_asahi' "$R"/bench-maps-*.txt
grep -q 'mesa-glvnd-prefix/lib/libgallium' "$R"/bench-maps-*.txt
journalctl -k -b --after-cursor="$cursor" --no-pager >"$R/concurrent-dmesg.log"
if grep -Ei 'IOMFB: power on -> off|dcp_poweroff\(\) done' "$R/concurrent-dmesg.log"; then echo DISPLAY_ABORT; exit 7; fi
awk '$2 ~ /die|apple_pmp_hotspot/ && $3>=10000 {if(!n++||$3<min)min=$3;if($3>max)max=$3}END{print "valid samples",n,"min",min,"max",max;exit(n<100)}' "$R/concurrent-thermal.log"
timeout 5 "${E[@]}" qdbus-qt6 org.kde.KWin /KWin supportInformation >"$R/kwin-after.txt"
grep -Eiq 'OpenGL renderer string:.*Apple M3' "$R/kwin-after.txt"
cd "$P/build/fedora-firstboot-20261201"
timeout -k 2 15 "${U[@]}" ./smoke >"$R/compute-after.log" 2>&1
timeout -k 2 15 "${U[@]}" ./render >"$R/render-after.log" 2>&1
grep 'wrong=0' "$R/compute-after.log"; grep 'wrong=0' "$R/render-after.log"
echo 'PASS: selected benchmark suites and post-load correctness'
sync
