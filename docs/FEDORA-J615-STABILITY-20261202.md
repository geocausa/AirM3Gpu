# Fedora J615 stability checkpoint — 2026-12-02

Scope: physical 15-inch M3 MacBook Air J615/T8122 G15G C0, Fedora Asahi Remix 45 KDE prerelease, experimental 7.3.4 kernel, nominal cap8 (1338 MHz), AC connected. The December 1 base and recovery procedure remain mandatory. Do not infer other models, battery, suspend, full conformance or production readiness.

## What was corrected

| Failure / limitation | Correction and evidence |
|---|---|
| Vulkan WSI mixed native/dummy sync payloads | Compare actual payload sync types before dispatching wait_many. Selected official sync and Wayland tests completed. |
| T8122 timestamp boundaries following query resets | End an existing compute stream before a pending start stamp; preserve the G15G start boundary when combining streams. Timestamp cases 16/16 passed. |
| Native Wayland presentation without explicit or dma-buf semaphore sync | Internal native G15G capability causes WSI to wait for the submitted per-image render fence before committing the buffer. Native explicit, forced missing sync and attachment-failure controls passed correct pixels and multi-swapchain/mixed-fence tests. Negative controls simulate these conditions; no blanket Zink CPU prewait removal. |
| Firefox Zink render-pass assertion | Threaded invalidation is a prediction; resource changes can force actual depth/stencil STORE. Permit the assertion's narrow split only when tracked invalidation, resource changes, actual STORE on every active depth/stencil attachment and no resolve are all present. Assertion remains for other states. |
| Whole-desktop GPU translation fault when leaving fullscreen / resizing even without video | Traced the three fault addresses to a successfully mapped reimported GEM range, without an explicit subsequent unbind. Deferred close cleanup could remove a new mapping of the same GEM. Wait outside reservations for the object's prior cleanup; recheck under map admission and retry on EAGAIN. Submit diagnostics retained; no loosened command validation. |
| KDE launched Firefox with the previous Mesa prefix | Actual crash dump showed old mapped libraries and direct /usr/bin/firefox ExecStart. Refreshed systemd/D-Bus application environment and restarted only plasmashell, checked direct launch maps. Updated the candidate-gated generator and dispatcher persistently; no fresh-boot test yet. |

The exact tested Linux source delta is in [the development branch](https://github.com/geocausa/linux/commit/8fb8de4ac42ab7ac8244588a5919615f91d3607f) and [source bundle](../repro/fedora-j615-20261202/). Linux branch source tree matches local commit 9c8769a4fe276f067b735ce6e15ebf285486db3a (different commit metadata because publication used the GitHub API). Unrelated local Apple SoC changes excluded.

## Physical regression

The first two hardware trials reproduced a translation fault in ordinary window resize (default and depth=1). Trace-guided fix tested on two independent candidate boots, with and without KWin ioctl tracing. The second boot was clean of that trace preload. On that boot:
- Native compute 4096 outputs and render 256 pixels correct; 3217 compute rounds / 32 s; concurrent KDE workload 3308 rounds / 60 s.
- Raster window churn: 24 windows, 12 rounds, 1239 paints. GL: 12 windows, 6 rounds, 655 successful swaps, no errors. Apple M3 renderer.
- Firefox local VP9 720p / 2160p / 1440p transitions repeated, including immediate enter/exit, closure, and four post-close renderer checks for each stage. No targeted kernel faults; result HARDWARE_SCOPED_PASS. Additional wrapper playback test passed.
- Selected Vulkan CTS 45 external-memory cases completed on the corrected kernel and combined client stack: 34 Pass, 11 NotSupported, 0 Fail, no missing/duplicate cases.
- Earlier clean native Mesa selected CTS: 113 cases completed, 91 Pass, 22 NotSupported, 0 Fail (18 memory; 36/55 sync; 16 timestamps; 21/24 Wayland WSI). Earlier tests predate the new kernel lifetime correction.
- Real YouTube testing was incomplete (quality transitions/pre-roll stalling). After the owner reported another Firefox crash, the dump proved it was running the old Mesa prefix; no new kernel fault. Corrected actual client environment, verified both library mappings. Owner subsequently reported no apparent crash but uncertain performance. This is not a controlled real-world playback pass.

## Pinned artifacts (local; not distributed)

- Signed asahi.ko: f8afe8819aca53acc59d163615052729aa2ac7a0a216c53ac5d2b4ead3e24d72
- Client libgallium-26.3.0-devel.so: b7b2d1c77d2e95c48a1f5a41deae182983c58fed9f3084c777c66579b6ab1922
- Client libvulkan_asahi.so: 0572e2cd20ceed32fc82ea92bff2e328d455b04ef0b2f1c214c86e891c0134b7
- Native ICD JSON: b5aa37e4069142fa068ceba2847ed08d7e86256f883fcf5aaf8cee3c31094008

## Remaining work

Review lifetime fix for adversarial concurrent close/reimport (the EAGAIN retry path and wait bounds), full fresh integrated build, boot qualification of persistent application environment, longer loaded endurance, selected and then full CTS, daily browser/game frame pacing and cross-OS matched benchmark. Video codec driver probe currently fails for missing apple/avd-fw-v4-t0.bin; no decoder acceleration claim. The private Mesa build disabled Gallium VA; a supported userspace decode path is also required. Do not publish Apple firmware. Thermal fail-safe caps at most 1056 MHz on invalid sensor readings; retain the protection. Stock remains default; AC required; suspend blocked until qualified.
