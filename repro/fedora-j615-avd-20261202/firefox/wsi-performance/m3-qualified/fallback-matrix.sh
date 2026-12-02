#!/bin/bash
set -euo pipefail
Q=$1; X=$2; N=$3
U=(runuser -u workhorse -- env XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-1)
G=(LD_LIBRARY_PATH="$X/lib" LIBGL_DRIVERS_PATH="$X/lib/dri" GBM_BACKENDS_PATH="$X/lib/gbm" __EGL_VENDOR_LIBRARY_FILENAMES="$X/share/glvnd/egl_vendor.d/50_mesa.json" MESA_LOADER_DRIVER_OVERRIDE=zink)
"${U[@]}" timeout 8 kscreen-doctor --dpms on
cursor=$(journalctl -k -b -n1 --show-cursor --no-pager | sed -n 's/^-- cursor: //p')
for path in explicit dmabuf missing attach_failure; do
 E=(); V="$N/share/vulkan/icd.d/asahi_icd.aarch64.json"
 case "$path" in
 explicit) V="$X/share/vulkan/icd.d/asahi_icd.aarch64.json";;
 dmabuf) E=(M3_CONTRACT_DISABLE_EXPLICIT_TEST=1);;
 missing) E=(M3_CONTRACT_DISABLE_EXPLICIT_TEST=1 M3_CONTRACT_MISSING_SYNCFILE_TEST=1);;
 attach_failure) E=(M3_CONTRACT_DISABLE_EXPLICIT_TEST=1 M3_CONTRACT_FAIL_ATTACH_TEST=1);;
 esac
 for mode in default fifo; do
  tag="$path-$mode"; F=(); if [[ "$mode" == fifo ]]; then F=(--swap-mode=fifo); fi
  systemctl is-active --quiet m3-gpu-session-guard; test "$(cat /sys/class/power_supply/macsmc-ac/online)" = 1
  "${U[@]}" "${G[@]}" "${E[@]}" VK_DRIVER_FILES="$V" WAYLAND_DEBUG=1 timeout -k 3 15 glmark2-wayland --size 1920x1080 "${F[@]}" -b build:nframes=120 > "$Q/$tag.log" 2>&1
  grep -q 'Apple M3' "$Q/$tag.log"
  python3 - "$Q/$tag.log" "$path" <<'PY'
import pathlib,sys,json,re
p=pathlib.Path(sys.argv[1]);s=p.read_text(errors='replace');mode=sys.argv[2]
d={'test':p.stem,'acquire':s.count('set_acquire_point'),'release':s.count('set_release_point'),'precommit_fence':s.count('M3_CONTRACT: pre-commit fence completed'),'attach_failure':s.count('M3_CONTRACT: simulated attach failure after export')}
if mode=='explicit':assert d['acquire']==d['release']==120,d
else:assert d['acquire']==d['release']==0,d
if mode=='missing':assert d['precommit_fence']==120,d
elif mode=='attach_failure':assert d['attach_failure']==120,d
else:assert d['precommit_fence']==d['attach_failure']==0,d
assert 'Score:' in s and not re.search(r'VK_ERROR_DEVICE_LOST|eglSwapBuffers failed|Assertion.*failed',s),d
print(json.dumps(d))
PY
  if journalctl -k -b --after-cursor="$cursor" --no-pager | grep -Ei 'UBSAN|GPU.*fault|DART.*fault'; then exit 1; fi
 done
done
journalctl -k -b --after-cursor="$cursor" --no-pager > "$Q/kernel.log"
echo FALLBACK_PROTOCOL_MATRIX_PASS
