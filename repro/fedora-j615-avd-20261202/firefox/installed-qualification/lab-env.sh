#!/bin/bash
# Explicit local test only: no fallback onto stock boot, no public network,
# no profile or system library changes. Source from the supervised test shell.
set -euo pipefail
test "$(id -u)" = 1000
test "$(uname -r)" = 7.3.4-m3-fedora734-port-probe
grep -Eq '(^| )asahi\.t8122_pstate_cap=8( |$)' /proc/cmdline
test "$(cat /sys/class/power_supply/macsmc-ac/online)" = 1
systemctl is-active --quiet m3-gpu-session-guard.service
test "$(readlink /proc/self/ns/net)" != "$(readlink /proc/1/ns/net)"
ip -j link | python3 -c 'import json,sys; a=json.load(sys.stdin); assert len(a)==1 and a[0]["ifname"]=="lo" and "UP" in a[0]["flags"]'
test -z "$(ip route show default)"
test -z "$(ip -6 route show default)"
D=/opt/m3-gpu-lab-161
(cd "$D"; sha256sum -c SHA256SUMS --quiet)
unset LD_PRELOAD HK_SYSMEM LIBVA_V4L2_TRACE
for k in $(compgen -e); do
 case "$k" in MOZ_DISABLE_*SANDBOX*|MOZ_SANDBOX_ALLOW*|MOZ_SANDBOX_PERMISSIVE*) echo "Unexpected sandbox override: $k" >&2; return 1;; esac
done
export LD_LIBRARY_PATH="$D/mesa/lib"
export LIBGL_DRIVERS_PATH="$D/mesa/lib/dri" GBM_BACKENDS_PATH="$D/mesa/lib/gbm"
export __EGL_VENDOR_LIBRARY_FILENAMES="$D/mesa/lib/50_mesa.json"
export VK_DRIVER_FILES="$D/mesa/lib/asahi_icd.aarch64.json"
export MESA_LOADER_DRIVER_OVERRIDE=zink LIBVA_DRIVER_NAME=asahi LIBVA_DRIVERS_PATH="$D/mesa/lib"
export LAB_GRAPHICS_MODE=candidate LAB_GRAPHICS_PREFIX="$D/mesa" LAB_FIREFOX_BINARY="$D/firefox/firefox"
