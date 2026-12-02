# J615 AVD video decode research checkpoint — 2026-12-02

This is separate from GPU rendering. No firmware binaries, personal browser data, raw logs or boot images are distributed. Retain the December 2 GPU recovery and experimental AC-only admission. The live decoder is VP9-only, bound using a temporary private firmware search directory; no system-wide firmware install or boot service enabled. The reference bind helper needs local path adaptation, verified firmware hash, and an admitted candidate boot. It must not be used on stock or with an unqualified AV1-enabled firmware.

## Source inputs and reproduction

- Open-source MIT firmware: https://github.com/AsahiLinux/avd-fw/tree/c870554fce20b9ee5ac46885c698d11e6a313948 ; source archive SHA256 9140b80ebdd0289d5956fd0b0beed7005ffb744e78b5136c6284e2d986f6eb13.
- VA-API userspace driver: https://github.com/AsahiLinux/asahi-va-driver/tree/60e1558f1585ebc9519843cb753e957a7cbb1373 ; source archive SHA256 8233a8bd4263bc570e5f90bbbc73e8e9b64687b1b1090f3ba6946323e88b6b4e.
- Fedora libva 2.24.1-2.fc45 and matching signature-verified libva-devel package (headers extracted to a private build directory), libdrm-devel 2.4.134-2.fc45; Meson/Ninja, Clang/LLVM and GCC.

Use the pinned checkout. For an archive without .git, the lab replaced the meson.build version run_command with the literal firmware commit SHA, preserving the version string (no runtime logic change). Build VP9 only:

```sh
meson setup fw-vp9-build avd-fw --cross-file=avd-fw/llvm.ini -Dvideo-codecs=vp9 --buildtype=release
ninja -C fw-vp9-build apple/avd-fw-v4-t0.bin
meson setup va-build asahi-va-driver --prefix="$PWD/va-prefix" --libdir=lib -Ddriverdir="$PWD/va-prefix/lib/dri"
ninja -C va-build
meson install -C va-build --no-rebuild
```

Lab VP9-only firmware: 73728 bytes, magic AVDc at offset 0x400, codec mask 4 at 0x404; SHA256 52e09a4d96bd36bd569baffa0bceafdeefd2bc454a90f240c38bddf155a6632e. VA driver SHA256 9228c6299f793e4bbcaa83286122f44c8680a05ee09bf2dfa284db3b90f8265b. Rebuild hashes may vary with compiler or version metadata; review rather than bypass the bind helper's fingerprint. Do not copy firmware into global system search paths or disable Firefox sandbox.

## Hardware tests

The initial all_free build advertised VP9 and AV1 and successfully bound the existing kernel driver. FFmpeg VA-API selected the actual AVD V4L2 request decoder. Exact NV12 frame MD5 comparisons against CPU output passed 90/90 720p, 180/180 1440p, 180/180 2160p VP9. After restricting the firmware to VP9 only, all 450 comparisons passed again. No new UBSAN, GPU or DART faults in the second VP9 comparison window. The generated fixtures are 30 fps; these tests do not prove real-world 4K60 rendering.

Three runs of 240 frames per mode/resolution, FFmpeg null sink (no output download), gave median 1440p 132.74 fps hardware vs 107.05 fps software, CPU time 0.102 s vs 6.184 s; 2160p 74.77 fps hardware vs 282.69 fps software, CPU time 0.136 s vs 4.172 s. Throughput is clip-specific and is not display or browser performance. Exact-frame tests included download and hashing and have different CPU/time cost. VP9 profile 0 tested; profile 2 advertised but not tested.

Example private test, with generated VP9 input and locally verified render/decoder device identity:

```sh
ffmpeg -hide_banner -i sample.webm -vf format=nv12 -an -frames:v 90 -f framemd5 cpu.md5
LIBVA_DRIVER_NAME=asahi LIBVA_DRIVERS_PATH="$PWD/va-prefix/lib/dri" ffmpeg -hide_banner -hwaccel vaapi -hwaccel_device /dev/dri/renderD128 -hwaccel_output_format vaapi -i sample.webm -vf hwdownload,format=nv12 -an -frames:v 90 -f framemd5 hardware.md5
diff <(grep -v '^#' cpu.md5) <(grep -v '^#' hardware.md5)
```

## Known failures and next work

AV1 test: 87/90 exact matches; frames 0,1,89 differ. Independent GStreamer stateless AV1 test generated UBSAN array index -1 reports at avd-av1.c:450,480,580,581. The raw GStreamer output had padded layout and was not a valid tightly packed comparison. AV1 disabled by rebuilding firmware with VP9 only and safely unbinding/rebinding the idle device. Do not enable AV1 for general playback yet.

Experimental, **not deployed** patch under experimental/ avoids inter-reference array access for intra frames and rejects out-of-range inter indices before job construction. Extracted validation helper passed 8192 host-side controls with ASan/UBSan; full kernel build, valid intra header semantics, physical pixel checks and VA output ordering remain unqualified. Do not treat this as a complete AV1 security audit or apply it to the qualified GPU delta.

Firefox disposable-profile local VP9 regression (720p/1440p/2160p) passed repeated fullscreen changes and closure with the corrected GPU stack and sandbox enabled. The RDD logs showed vaInitialize/VA-API device creation failed; private library loading/device access need separate diagnosis. No browser video hardware decoding claim. No global sandbox weakening. A proper scoped sandbox/device integration and zero-copy presentation test remain next steps.

## Follow-up physical qualification (13:20 GMT)

[4K60 hardware playback](presentation/) independently verified 240/240 exact frames, 85.29 fps decoder-only, 720/720 sink-rendered frames over three panel-on short tests and 3598/3600 over one minute fullscreen. [Firefox integration review](firefox/) confirms both sandbox barriers and exact upstream patch applicability; isolated offline RDD-only diagnostic proves actual Firefox AVD use, not a deployable sandboxed solution.

The AV1 kernel reference-index candidate now also compiles into the exact Fedora kernel object set: 129 undefined symbols identical, same vermagic and signer. Signed candidate module SHA256 ed88e96a894fc30599b8b296f56114ac4487457adc2f456e2dce0749cbdd9a22. A temporary appropriately SELinux-labelled module location was used, original module never replaced; initial home-directory insertion correctly denied by SELinux. Independent GStreamer test uses actual VideoMeta offsets/strides to compare only visible NV12 rows (buffer length 2948096; stride 1280/1280, offsets 0/921600). 90/90 AV1 frames match the software reference and the prior UBSAN index warnings did not recur. VA-API still 87/90, frames 0,1,89 mismatch, with passthrough frame-rate mode and 1 or 4 decode threads. This local synthetic input is a scoped physical pass for the bounds fix, not general AV1 qualification. Candidate removed and original signed module/VP9-only firmware restored after both trials. No AV1 general-use enablement. Further VA-API deferred output and surface lifetime investigation required.

## AV1 VA-API follow-up (13:47 GMT)

[Deferred picture lifetime correction](av1-va/) fixes the original frame0/1 and final-frame errors. 1272/1272 AV1 frame matches (including 4K60 and 720p10-bit), 690/690 VP9 regression. AV1 decode-only 4K median125.65fps vs software58.14fps on new fixture. Direct Wayland 30-second AV1 diagnostic delivered1800/rendered1799 with QoS feedback disabled; normal QoS still drops frames upstream. Original VP9-only runtime restored after trials, no production AV1 or Firefox deployment claim.

## Additional fail-closed wait and Firefox qualification preparation (14:16 GMT)

[Wait-error propagation candidate](av1-va/wait-errors/) builds and passes extracted-function mock tests; not yet physically tested. [Sandbox qualification harness](firefox/sandbox-qualification/) has a passing live topology-selection model and synthetic evidence-checker controls; actual browser compile/runtime testing still pending. Existing VP9-only runtime retained. No claim of full lifetime correctness.

## Sandboxed Firefox physical qualification (15:07 GMT)

[Runtime results and two additional Firefox research patches](firefox/runtime-qualification/) document successful hardware VP9 and AV1 playback with RDD filtering intact, exact decoder handles, explicit camera controller denial, and zero software fallback on final combined candidate. AV1 false-slow fallback corrected via a rolling budget gate. Wait-error VA patch now physically tested 690/690 VP9 and 486/486 AV1 exact frames. Scope: isolated generated local media, not a production browser or full conformance/security qualification. Original VP9-only runtime restored; no permanent browser or AV1 install.

## Separate installed lab candidate (15:22 GMT)

[Installed qualification and endurance results](firefox/installed-qualification/) cover the root-owned separate Firefox/Mesa/VA package, 40s VP9 and 150s AV1 4K60 playback, repeated transitions, matched 60Hz diagnostic control and sandbox/decoder evidence. Original VP9-only kernel runtime restored; no normal-profile or system-browser replacement. Callback cadence discrepancy requires independent compositor/panel verification.

## Presentation cadence and native throughput recheck (16:16 GMT)

[Independent Wayland presentation tests and matched controls](firefox/presentation-cadence/) show accelerated EGL windowed60.0/fullscreen59.3 presentations per second (simple clear workload), browser rAF near60Hz and rVFC near25Hz with both hardware and software VP9 decode. The 25Hz callback is not a GPU refresh cap. Matched native scores Vulkan694, GL window354, GL offscreen726 are within a few percent of prior results. No driver source change or macOS parity claim.

## Honeykrisp Wayland performance correction

[WSI profiling and candidate](firefox/wsi-performance/) isolates the missing Honeykrisp exception in Zink's pre-present blocking workaround. Private candidate retains actual Wayland acquire/release fence points. Matched selected six-scene 1080p GL score361->689, simple geometry487->979.5 FPS paired mean,12-window/713-swap pixel-readback regression clean. Candidate not installed into the live desktop/browser; non-explicit-sync fallback, endurance and broader integration review required.

### M3-only WSI qualification
[Refined patch and qualification](firefox/wsi-performance/m3-qualified/) supersede the broad experimental Honeykrisp exception with direct driver/vendor/T8122 scope and pinned Vulkan pair. Eight synchronization-path tests, independent compositor presentation, offline VP9/AV1, 36-window lifetime regression and matched installed GL score349->687 passed. Separate package wsi2; live KDE and stock recovery unchanged. Still not production-ready or a universal driver-ID contract.

### Nested KDE and heavy-scene profiling
[Nested compositor and terrain qualification](firefox/wsi-performance/kde-heavy-qualification/) records both Mesa stacks driving isolated nested KWin with the same accelerated client, 1188 presentations and 1616 checked swaps without discards/pixel errors. Heavy postprocessing resolution/effects controls identify the remaining complex-scene cost, not a new driver patch. Physical KWin and recovery unchanged.

### GPU postprocessing timing and selected CTS
[GPU pass timing and conformance](firefox/wsi-performance/pass-timing/) adds a four-pass surfaceless GL workload with complete CPU-reference pixel checks, plus instrumentation-overhead controls (per-pass timestamps add 7–55% wall time) and 50 selected Vulkan CTS cases (48 pass, 2 unsupported, 0 fail). No speculative driver change or macOS parity claim.

### Metal comparator and graphics-only deployment staging
[macOS comparator, thermal and staging](firefox/wsi-performance/macos-thermal-staging/) provides uncompiled native Metal source for the same four-pass workload, read-only idle/load/idle thermal evidence and a separately verified graphics-only Mesa package. No macOS measurement or physical KDE switch yet. Idle temperature sentinels are corroborated, protective cap remains in place.

### Physical KDE trial
[One-shot physical KDE qualification](firefox/wsi-performance/physical-kde/) records the startup permissions failure, successful automatic stock recovery, corrected retry with hardware KWin/Plasma and full-resolution pixel pattern, 60s concurrent workload and watchdog admission. No persistent stock-default change. Video decoder remains separate.
