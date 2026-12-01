# Fedora J615 hardware qualification — 2026-12-01

Physical 15-inch MacBook Air M3, J615/T8122, G15G C0, 10/10 cores. Experimental Fedora kernel 7.3.4-m3-fedora734-port-probe and private Honeykrisp/Zink Mesa 26.3.0-devel. Stock 7.3.4-401.asahi.fc45.aarch64+16k restored after each trial.

All eight firmware-table states achieved actual/current firmware state. Cap1 tiny eight-second probe used a different workload; do not compare its rounds directly. Caps2–8 used identical 1,048,576-thread exp20 compute for 32 seconds. Each native correctness check had 4096/4096 values and 256/256 clear pixels, zero errors. No targeted fatal GPU/DART errors.

| Cap | Nominal MHz | Rounds / elapsed seconds | Valid active die samples | Min–max C |
|---:|---:|---:|---:|---:|
| 1 | 338 | 6107 / 8 (different smaller workload) | — | 30.085–30.458 |
| 2 | 618 | 1529 / 32.010976 | 104 | 32.165–35.006 |
| 3 | 796 | 1978 / 32.012291 | 104 | 37.365–38.464 |
| 4 | 928 | 2247 / 32.008023 | 104 | 39.074–41.978 |
| 5 | 1056 | 2594 / 32.010111 | 102 | 40.619–42.150 |
| 6 | 1170 | 2786 / 32.000266 | 102 | 40.345–43.243 |
| 7 | 1278 | 3086 / 32.004971 | 104 | 40.594–45.012 |
| 8 | 1338 | 3187 / 32.007347 | 103 | 40.162–47.221 |

Cap7 first attempt returned directly to stock after a PMU boot error (1 boot error, 0 panics, no candidate Linux journal); identical single repeat passed. Cause unknown. Cap8 repeated successfully twice more (3191/32.002542 s and 3153/32.004503 s). Actual/current state 8 and SGX state 0x8 confirmed; clock telemetry field was zero, so MHz values are nominal table values only. Cap 5->6->7->8 observed on fresh active SoC die readings; idle invalid reading caused 8->5 fallback.

## KDE

Private GLVND enabled Mesa and capability-free private KWin copy, system Mesa unchanged. KWin renderer: zink Vulkan 1.4(Apple M3 (G15G C0) (MESA_HONEYKRISP)), OpenGL ES 3.2 Mesa 26.3.0-devel. Native eDP-1 2880x1800@60, AR30 framebuffer owned by KWin; hardware renderer confirmed via D-Bus and private Vulkan library maps. Cap1 four-color compositor readback and concurrent 10s compute passed; cap8 first active-window capture selected the wrong window, manual full-screen capture passed. The corrected automated full-screen test passed four colour counts 1295928, 1296000, 1212408, 1212480 (2880x1800). Raw screenshot removed.

Final cap8 concurrent animated fullscreen Qt + native Vulkan compute: 3333 rounds / 60.001363 s, finite sample, 197 valid die readings 43.849–49.163 C. Concurrent-only kernel journal twice reported runtime cap8, firmware peak8; KWin hardware renderer unchanged after workload; no targeted fatal GPU/DART errors. Successful exact stock return confirmed, original packaged KWin and no one-shot/controller state. The 180-second independent return timer was never extended.

## Limits / next work

- Source reconstruction tested: 96,549 kernel candidate paths, 537 m1n1 sources; clean stage2 bit identical; 75 G15 host tests, 38 CPU tests, 18 ABI facts and 92 Mesa CPU/shim tests. Not full CTS.
- Unexplained early boot failure, DCP PMU/default framebuffer and missing EDID warnings remain. Compositor capture/DRM state does not independently verify optical panel output.
- 60 seconds concurrent operation is not long thermal soak, gaming benchmark, battery/power validation, suspend/resume or permanent daily-use qualification. No claim of parity with macOS or all M3 variants. Do not change the default boot until reliability is qualified.
- Next: root-cause boot reliability and display warnings; longer independently recovered, thermally monitored desktop/compute tests; broader graphics and suspend/resume qualification.

Raw logs and machine-specific identifiers are retained privately. This public summary reports derived measurements, not raw log dumps.
