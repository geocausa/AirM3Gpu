#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
test "$(uname -s)" = Darwin
test "$(uname -m)" = arm64
test "$(sysctl -n machdep.cpu.brand_string)" = "Apple M3"
pmset -g batt | grep -q "AC Power"
xcrun --find clang++
test ! -e results-macos
mkdir results-macos
xcrun clang++ -std=c++17 -O2 -fobjc-arc -Wall -Wextra -Wno-deprecated-declarations -framework Foundation -framework Metal metal-pass-timing.mm -o results-macos/metal-pass-timing
sw_vers > results-macos/os.txt
system_profiler SPDisplaysDataType > results-macos/display.txt
for r in 1 2; do
 for pair in '960 540' '1920 1080' '2880 1620'; do
  read -r w h <<< "$pair"
  pmset -g batt | grep -q "AC Power"
  results-macos/metal-pass-timing "$w" "$h" > "results-macos/${w}-${r}.log"
  grep '^PASS$' "results-macos/${w}-${r}.log"
 done
done
