# GPU postprocessing timing and selected conformance, 2 Dec 2026

Same guarded physical J615 cap8 boot, exact wsi2 paired Mesa libraries, surfaceless EGL OpenGL core, hardware M3 renderer. Original physical KWin and normal Firefox unchanged. No new driver patch in this round.

Build the two standalone clients as an ordinary user, with system EGL and GL headers:

```sh
gcc -O2 -Wall -Wextra -Werror pass-timing.c -o pass-timing $(pkg-config --cflags --libs egl gl)
gcc -O2 -Wall -Wextra -Werror control.c -o control $(pkg-config --cflags --libs egl gl)
```

Use exact /opt/m3-gpu-lab-161-wsi2/mesa/lib environment from the previous qualification, AC and active guard, bounded timeout, no concurrent workload. Run pass-timing WIDTH HEIGHT for 960x540,1920x1080,2880x1620. Four RGBA8 framebuffer passes: procedural 16-pixel checkerboard, horizontal and vertical 9-tap binomial blur (integer weights 1,8,28,56,70,56,28,8,1 divided by256), final half blend of original and blurred. Edge clamp, no dithering or blending. Read back every pixel of all four targets against CPU reference. All three resolutions exact first three passes; final blend max error1, zero channels outside tolerance. FNV hashes identical across all instrumentation controls. 64-bit timestamp counter, nondecreasing per-frame timestamps. Initial 30-frame median pass durations at1080p 1.4914/1.5471/1.4352/1.4571ms. These are pipeline-boundary diagnostics, not isolated pure shader times.

## Measurement perturbation control

control WIDTH HEIGHT MODE runs 16 warmup and120 measured frames. MODE0 no timestamp writes; MODE1 only before and after whole batch; MODE2 timestamps at each pass boundary. Repeat in order 0,1,2,2,1,0. All 18 control runs passed full pixel readback. Mean wall ms/frame for modes0/1/2:
* 960x540: 2.327/2.362/3.609 (per-pass timestamp overhead55.1%)
* 1920x1080: 5.413/5.345/6.576 (21.5%)
* 2880x1620: 12.737/12.762/13.669 (7.3%)

Batch boundary measurements closely follow uninstrumented throughput. Honeykrisp hk_CmdWriteTimestamp2 terminates an ordered pass merge and flushes deferred clears, and hk_sync_write_timestamp may end existing command streams to preserve ordering. Per-pass timestamp instrumentation itself can therefore change scheduling; do not interpret these numbers as pure pass cost or remove required synchronization. No fixed-clock or thermal bypass, only short bounded runs, no matched macOS measurement yet. Workload is synthetic, not an exact glmark2 terrain clone.

## Selected Vulkan CTS

Use pinned VK-GL-CTS 1.4.7.1 binary already built for Wayland, exact candidate Vulkan library, run from CTS binary directory with each supplied .cases file, watchdog enabled, image/shader log output disabled, bounded 85s timeout per group. Compare QPA results against exact case lists. Renderpass dependency tests 24/24 Pass; compute22/24 Pass plus2 NotSupported; concurrent query tests2/2 Pass. Total48 Pass,2 NotSupported,0 Fail, no missing/duplicate/unexpected. Unsupported cases: concurrent_compute (requested queues couldn't be created) and float64_isnan_isinf (shaderFloat64 not supported). Not full certification; these cases test native Vulkan, not a GL CTS suite. No targeted GPU/DART/UBSAN messages in the scoped kernel logs.

Results JSON contains raw numeric timestamp deltas, full-image check summaries, selected case summaries and exact library/source hashes. Source and aggregate evidence only, no binary redistribution.
