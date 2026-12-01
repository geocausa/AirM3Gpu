#!/bin/bash
set -euo pipefail
D=/var/lib/hostfabric/m3-fedora-firstboot-20261201
P=/home/workhorse/Projects/m3-gpu
B=$P/build/mesa-glvnd-prefix
L=$P/logs/performance-ladder-20261201
cap=$(tr ' ' '\n' </proc/cmdline | sed -n 's/^asahi.t8122_pstate_cap=//p')
[[ "$cap" =~ ^[2-8]$ ]] || exit 2
R="$L/cap$cap-$(cat /proc/sys/kernel/random/boot_id)"
mkdir -m700 "$R"
exec >"$R/collector.log" 2>&1
date -Ins
uname -r
cat /proc/cmdline
test "$(uname -r)" = 7.3.4-m3-fedora734-port-probe
grep -q 'candidate-running-stock-assets-restored' "$D/state.json"
test "$(sha256sum /boot/efi/m1n1/boot.bin | cut -d' ' -f1)" = 3781d6d2997bc083512724794d9200052b036c446ad808b51a12fcf7743d879b
systemctl is-active m3-fedora-firstboot-return.timer
! grep -Eq 'asahi.m3_thermal=(off|hold)' /proc/cmdline
dmesg >"$R/dmesg-before.txt" 2>/dev/null || true
if [ ! -s "$R/dmesg-before.txt" ]; then journalctl -k -b --no-pager >"$R/dmesg-before.txt"; fi
grep -E "M3 G15G start: armed .*pstate_cap=$cap( |$)" "$R/dmesg-before.txt" | tail -1
safe=$((cap<5?cap:5))
grep -E "M3: thermal limit on .*runtime cap $safe\.\.=$cap " "$R/dmesg-before.txt"
U=(runuser -u workhorse -g render -G video -- env VK_DRIVER_FILES="$B/share/vulkan/icd.d/asahi_icd.aarch64.json" LD_LIBRARY_PATH="$B/lib")
cd "$P/build/fedora-firstboot-20261201"
timeout -k 2 15 "${U[@]}" vulkaninfo --summary >"$R/vulkaninfo.log" 2>&1
grep 'Apple M3' "$R/vulkaninfo.log"
timeout -k 2 15 "${U[@]}" ./smoke >"$R/compute.log" 2>&1
timeout -k 2 15 "${U[@]}" ./render >"$R/render.log" 2>&1
grep 'wrong=0' "$R/compute.log" "$R/render.log"
cd thermal-probe
# 32s sustained compute, matching the 1M-thread cap1 test; observe actual thermal feedback.
timeout -k 2 40 "${U[@]}" ./probe 32 20 >"$R/thermal-probe.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
start=$SECONDS; last_valid=$SECONDS
while kill -0 "$pid" 2>/dev/null; do
  valid=0
  for z in /sys/class/thermal/thermal_zone*; do
    n=$(cat "$z/type"); t=$(cat "$z/temp")
    printf '%s %s %s\n' "$(date +%T.%3N)" "$n" "$t" >>"$R/thermal-samples.log"
    if [[ "$n" == *die* && "$t" =~ ^-?[0-9]+$ ]]; then
      if (( t >= 75000 )); then echo THERMAL_ABORT; systemctl --no-block start m3-fedora-firstboot-return.service; exit 3; fi
      if (( t >= 10000 && t < 75000 )); then valid=1; fi
    fi
  done
  if (( valid )); then last_valid=$SECONDS; fi
  if (( SECONDS-start > 8 && SECONDS-last_valid > 5 )); then
    echo SENSOR_ABORT; systemctl --no-block start m3-fedora-firstboot-return.service; exit 4
  fi
  sleep .3
done
wait "$pid"
trap - EXIT
cat "$R/thermal-probe.log"
grep -q 'finite=1' "$R/thermal-probe.log"
dmesg >"$R/dmesg-after.txt" 2>/dev/null || true
if [ ! -s "$R/dmesg-after.txt" ]; then journalctl -k -b --no-pager >"$R/dmesg-after.txt"; fi
grep -E 'M3: thermal: (runtime cap|SoC die|no SoC die)' "$R/dmesg-after.txt" >"$R/thermal-governor.log"
grep -E 'performance state after a job|firmware peak state' "$R/dmesg-after.txt" >"$R/firmware-states.log"
awk '$2 ~ /die/ && $3>=10000 {if(!n++||$3<min)min=$3;if($3>max)max=$3}END{print "valid samples",n,"min",min,"max",max;exit(n<10)}' "$R/thermal-samples.log"
if grep -E "firmware actual $cap( |$)|firmware peak state $cap( |$)" "$R/firmware-states.log" >/dev/null; then echo "PASS: observed firmware state $cap"; else echo "NOT QUALIFIED: firmware state $cap not observed"; exit 5; fi
grep -E "runtime cap [0-9]+ -> $cap " "$R/thermal-governor.log" | tail -3 || true
echo "PASS: native Vulkan compute/render and bounded workload at requested ceiling $cap"
date -Ins
sync
