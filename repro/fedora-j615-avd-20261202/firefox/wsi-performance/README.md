# Honeykrisp Wayland presentation serialization — physical research candidate

J615 M3, experimental Fedora Asahi 7.3.4 candidate, cap8, AC, guarded KDE, 2880x1800 60 Hz panel. Installed baseline Firefox/Mesa package and KWin remain unchanged. No thermal, voltage, or recovery protections removed.

## Controlled measurements

Use glmark2-wayland --size 1920x1080 --results fps:cpu with build:duration=4 and terrain:duration=4, separate -b options. Two interleaved runs each for default windowed, --off-screen=1, --off-screen=3 and --swap-mode=fifo. Build FPS 479.5, 557, 1047.5 and 60.5 respectively. Terrain 41.5,46,57 and37.5. Offscreen buffer-count control establishes the contribution of concurrency; offscreen is still a windowed surface in glmark2. Not a display cadence measurement.

Existing m3_pipeline_depth runtime parameter: default 0 (effective 2 on T8122), compare explicit 2,1,3,3,1,2 after warmup; restore 0 on exit. Build means 478.5,459.5,479.5 for depths 2,1,3; terrain42.5,39.5,42.0. Depth 3 not a meaningful improvement; no permanent scheduler change. CPU PMU cycles/instructions not supported on this kernel, so no claim about hardware utilization counters.

Client-only timing.c wraps libdrm drmIoctl, poll and ppoll, forwards original args, return and errno, accumulates counts and wall time across threads, prints only at exit. No ioctl payload reads. Test forwarding on /dev/null with forward-test.c; expect ENOTTY and unchanged poll timeout behavior. Build with system libdrm headers first and exact candidate Linux Asahi UAPI include after them:
```sh
gcc -shared -fPIC -O2 -Wall -Wextra -Werror $(pkg-config --cflags libdrm) -idirafter /path/to/linux/include/uapi/drm timing.c -o timing.so -ldl -pthread -Wl,--no-as-needed -ldrm
gcc -O2 -Wall -Wextra -Werror $(pkg-config --cflags libdrm) forward-test.c -o forward-test -ldrm
./forward-test
LD_PRELOAD="$PWD/timing.so" ./forward-test
```
Use LD_PRELOAD only for a disposable glmark2-wayland process, never the compositor or normal browser. Five-second build-only runs: default window 479 FPS, 4.063s aggregate SYNC_WAIT and 0.035s TIMELINE_WAIT; off1 558 FPS,4.604s timeline wait; off3 1053 FPS,4.197s timeline wait. Aggregate thread time can overlap; not GPU busy time or a causal breakdown by itself. Nonzero ioctl returns include availability probes; this profiler does not record errno categories. No kernel GPU faults observed.

## Source-level correction

In the exact previously hardware-qualified Mesa source, init_driver_workarounds enables implicit_sync for non-Mesa drivers but omits VK_DRIVER_ID_MESA_HONEYKRISP from its exceptions. kopper_present consequently inserts QueueSubmit and WaitForFences before QueuePresentKHR. Honeykrisp uses common Mesa WSI, which publishes explicit acquire/release timeline points or the dma-buf synchronization path. The live compositor advertised wp_linux_drm_syncobj_manager_v1 and baseline Wayland protocol trace observed 60 acquire and 60 release requests for a 60-frame workload.

honeykrisp-wayland-present.patch restricts the skip of that legacy workaround to Honeykrisp plus KOPPER_WAYLAND. Other driver IDs and window systems retain existing behavior. Source-before and source-after SHA256s and candidate binary hash in results.json. Apply after the previously qualified combined Mesa source; patch roundtrip verified. Build a separate reflink copy of the prior corrected Gallium build tree, recompile only zink_kopper.c using its compile database command (convert external relative source include paths to absolute from original build directory, retain generated build-relative paths), relink libzink.a and libgallium using the saved prior link commands. Preserve the prior renderpass patch object and exact existing Vulkan library. Copy new Gallium into a separate private Mesa prefix only. The first compile needed the include-path adjustment; no change to source beyond the diff. Use candidate EGL manifest/library paths and original validated Vulkan ICD. Do not install over active Gallium.

Candidate protocol trace also observed exactly 60 acquire and 60 release requests. Paired original/candidate/candidate/original uninstrumented build+terrain tests, mapped exact Gallium paths verified during each run. Build averages 487 vs979.5 FPS; terrain41.5 vs42.5. Profiling build 488 vs979 FPS, binary sync wait sum4.22245s vs0.01533s; timeline wait remains (0.028s vs3.497s). Existing WSI synchronization is not removed. Full selected six-scene 1080p run (five seconds each): original 361 vs candidate689 score. Build489/984, texture488/969, shading522/1032, bump544/1018, desktop91/97, terrain41/43. A/B same resolution/scene options, no clocks forced. 12 OpenGL windows,713 paints and swaps, alternating color readback, repeated fullscreen/normal/resize/close; zero readback errors; GPU session guard retained, no targeted GPU/DART/UBSAN faults. These are workload-specific scores, not optical scanout or macOS parity. The six-scene candidate does more CPU work per second because it submits more frames.

## Remaining qualification and limitations

Research candidate only. Explicit-sync path verified on this compositor, not all possible Wayland configurations; review implicit/dma-buf fallback and error paths before general enablement, plus longer presentation/lifetime and browser tests, WSI/GL conformance and KWin replacement/reboot integration. Do not globally disable synchronization, change Vulkan semaphores, weaken recovery, or infer a universal 91% gain. No change to live compositor, installed browser/Mesa package, original VP9-only runtime, or stock boot. Runtime pipeline depth restored to 0. Source patch and results only; no binary or raw process logs distributed.
