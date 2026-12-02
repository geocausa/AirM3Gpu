# Nested KDE and terrain workload qualification (2 Dec 2026)

Same physical J615 M3 cap8 candidate boot with original guarded physical KWin. No live compositor replacement, kernel changes, clocks forced, or reboot. Exact M3-only paired Gallium/Vulkan package from ../m3-qualified remains pinned. The physical compositor PID remained unchanged throughout. Results are scoped research evidence, not full KDE or driver conformance.

## Nested KDE

The installed system lacked dbus-run-session and dbus-daemon. Download-only Fedora dbus-daemon-1.16.4-2.fc45.aarch64 RPM, signature/digest checked with rpmkeys, extract only usr/bin/dbus-daemon using rpm2cpio/cpio into a private unprivileged test directory (tools/usr/bin/dbus-daemon). Do not install RPM services or use the live session bus. Private-bus.conf is the test-only session bus config, no service activation; it is not a security sandbox. Launch as lab user in fresh evidence dirs with separate XDG config/cache/data/state, private session bus, nested Wayland socket and explicit parent display. The scripts are specific to the dedicated J615 lab. Use existing signed local package, not arbitrary downloaded executables.

Initial smoke used the new Mesa package, confirmed KWin OpenGL ES 3.2 Apple M3 renderer and mapped exact Gallium/Vulkan, wp_presentation and linux-drm-syncobj globals, 120-frame FIFO client at ~59 FPS. One client communication message during the smoke; not investigated to root cause. For comparison run nested-matrix.sh with arguments fresh mode evidence dir, compositor mesa/lib, client mesa/lib, previous presentation-cadence test executable directory, private bus/tools directory. Copy gl-churn.py to each fresh mode directory. Parent Wayland socket wayland-1 and nested socket m3-nested-20261202; preserve active physical session and run serially with bounded 75s timeout per mode. Baseline compositor /opt/m3-gpu-lab-161/mesa/lib, candidate /opt/m3-gpu-lab-161-wsi2/mesa/lib; candidate client fixed in both cases. Original patched KWin executable used in both. No normal browser, no daily settings, no persistent desktop changes. Guard/AC and targeted journal checks before and after. Verify no nested compositor/socket remains.

Native EGL clear at swap interval1: baseline 593 and candidate595 compositor presentations over 10 seconds, zero discards. Nested FIFO desktop60/60 FPS and terrain51/53 FPS at960x540. Two 6-round/12-window lifecycle runs 809/807 paints and swaps, alternating color readback correct, resize/fullscreen/close clean. Baseline logged one client communication message, candidate none; both remained responsive with renderer confirmed after workload. No targeted GPU/DART/UBSAN faults. Nested results are not a direct DRM compositor qualification or optical panel measurement.

## Heavy terrain workload

Run heavy-scene.sh as supervised lab operator using a new evidence directory, exact /opt/m3-gpu-lab-161-wsi2 package and active guard; no simultaneous benchmark/browser. 4 seconds per scene, offscreen three buffers at 1920x1080, 960x540, 2880x1620, then normal window at1920x1080. Four effects settings per resolution: default, bloom=false, tilt-shift=false, both false. FPS:
* off540: 67 / 102 / 74 / 228
* off1080: 49 / 85 / 61 / 177
* off1620: 38 / 54 / 48 / 125
* window1080: 43 / 71 / 51 / 147

Measured workload costs, not proof of a specific driver/compiler defect. Postprocessing contributes substantial rendering time; changing effects is a diagnostic control only, not a performance fix. CPU submission and GPU execution were not separated with hardware counters in this test; offscreen still creates a window surface. Single runs, one initial invalid die sample and clock ramp from conservative cap5 to8, no fixed clocks. 67 valid temperature samples, peak42.29C, no new targeted faults. Next: isolate passes and GPU timings, compare equivalent workload on macOS, investigate thermal sensor idle failure without bypassing safeguards; wider GL/Vulkan conformance and direct guarded compositor deployment remain open.
