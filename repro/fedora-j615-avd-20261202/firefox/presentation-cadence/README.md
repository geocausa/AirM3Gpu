# Presentation cadence and matched graphics throughput, 2 Dec 2026

Physical J615, installed root-owned candidate from ../installed-qualification, AC, cap8, existing guarded accelerated KDE. Panel mode 2880x1800 at 60 Hz, scale 1.5; no optical measurement. No driver/browser source changes in this investigation.

## Direct Wayland presentation feedback

Build the two minimal clients as an unprivileged user against installed wayland-client, wayland-egl, EGL and GLES2. Generate xdg-shell and presentation-time protocol code from the installed protocol XML:

```sh
for p in xdg-shell presentation-time; do
  x="/usr/share/wayland-protocols/stable/$p/$p.xml"
  wayland-scanner client-header "$x" "$p-client.h"
  wayland-scanner private-code "$x" "$p-protocol.c"
done
gcc -O2 -Wall -Wextra -Werror cadence.c xdg-shell-protocol.c presentation-time-protocol.c $(pkg-config --cflags --libs wayland-client) -o cadence
gcc -O2 -Wall -Wextra -Werror egl-cadence.c xdg-shell-protocol.c presentation-time-protocol.c $(pkg-config --cflags --libs wayland-client wayland-egl egl glesv2) -o egl-cadence
```

Run each with window then full, under a live Wayland session and bounded timeout (15-18 seconds). For EGL use the installed candidate Mesa library environment, not a global change. Both clients request a frame callback and wp_presentation feedback per submission. SHM CPU-fill window 960x540: 601 presented at 60.00/s, zero gaps >25ms. SHM fullscreen used a 2880x1800 buffer without adjusting for logical fractional scaling: 431 presented at 43.07/s, 168 gaps >25ms. This is NOT a matched fullscreen CPU-vs-GPU comparison: upload cost and geometry differ. EGL uses configured logical size (1920x1200 fullscreen), GL clear, swap interval 1. Renderer Apple M3 Honeykrisp/Zink. Window 599 presented at 60.00/s, fullscreen594 at59.30/s, 6 gaps >25ms. Zero discarded in all four; compositor-reported timestamps only, sequence field always zero in SHM feedback, not useful for sequence-loss counting. Basic clear workload, not complex scene/video scanout. JSON summaries include refresh period. A separate tracefs instance for drm_vblank_event produced no events during browser playback; removed afterward, not a proof of missing vblank.

## Browser timing and hardware/software decoder control

Use low-overhead physical-check.py, index.html and server.py with fresh evidence directory and fixtures as in installed qualification. No per-frame DOM attribute update or per-second fetch/fsync; page collects rAF and rVFC counters in memory and exports at stop. Actual installed VA path and RDD hardware/sandbox checks pass on full 4K sequence. 720p90/1 dropped, fullscreen4K900/7, windowed4K900/2,1440p150/0. Ordinary animation callbacks near60Hz; video callbacks near25Hz despite visible focused document. A matched 8s 720p hardware-vs-software control uses the same browser/build/graphics and media, separate disposable profiles: remove all stages except observe("WINDOWED_720",720,8). In software control only add prefs media.hardware-video-decoding.enabled=false and media.ffmpeg.vaapi.enabled=false, verify hardware=false decoder log (do not use hardware-only evidence checker for this control). Hardware198 rVFC/478 rAF vs software199 rVFC/475 rAF. Both close normally. The cadence discrepancy is independent of VA acceleration; no global GPU cap or driver fix inferred. Firefox HTMLVideoElement::WillFireVideoFrameCallbacks samples its image container and frame IDs; presentedFrames is an estimate of media advancement, not a physical scanout count. No optical verification or Firefox callback root-cause patch yet. The low-overhead 4K windowed run improved counters but a single observation does not establish causality. Keep default vsync and normal user browser unchanged.

## Matched native throughput

Repeat 1920x1080 five-second selected scenes and mailbox Vulkan/default GL swap modes from docs/FEDORA-J615-BENCHMARKS.md using the installed Mesa library prefix. Vulkan score694 vs689, GL windowed354 vs359, GL offscreen726 vs713. Same scene counts (7/6/6), actual Apple M3 renderer. Single matched run, not statistically significant improvement or regression, no macOS parity claim. Offscreen still creates a windowed surface; windowed overhead is unresolved, not a proved GPU bottleneck. Bounded per-suite timeout, AC and guard monitoring, temperature cutoff75C, valid SoC samples, scoped screen inhibition, no targeted kernel faults. Full per-scene FPS and valid/invalid temperature summaries in results.json. Stock boot, normal Firefox, AV1 activation and system-wide libraries unchanged.
