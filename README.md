# AirM3Gpu

Experimental bring-up and reverse-engineering work for Apple M3 / T8122 J615 G15G C0 on Linux.

This repository is the canonical public research checkpoint. Compilable Linux implementation history lives in `geocausa/linux`; raw proprietary and machine-local evidence remains private.

## Current state — 2026-12-02: Fedora stability and presentation corrections

The GPU translation-fault and Firefox render-pass fixes, corrected client Mesa environment, and selected Vulkan sync/timestamp/WSI/external-memory cases are documented in [today’s stability report](docs/FEDORA-J615-STABILITY-20261202.md) with [verified source delta and test references](repro/fedora-j615-20261202/). Two independent guarded cap8 boots passed targeted window, GL and Firefox lifecycle regressions. Real-world playback endurance, hardware video decoding, full conformance and performance parity remain unresolved. Experimental only; stock remains default.

Separate [AVD video-decoder checkpoint](repro/fedora-j615-avd-20261202/) records physically verified VP9 decoding through 4K, exact frame comparisons and CPU/throughput measurements. AV1 remains disabled after a kernel bounds warning, and sandboxed Firefox hardware decode remains unqualified.

## Previous state — 2026-12-01: Fedora Asahi KDE and full GPU state ladder

On a physical MacBook Air M3 J615 (G15G C0, 10 cores), the Fedora 7.3.4 port now passes native Vulkan compute/render, hardware-accelerated KDE Plasma (KWin Zink/Honeykrisp), all eight firmware performance states through nominal 1338 MHz, and a 15-minute segmented concurrent animated desktop + compute workload with active display verified throughout. Native 2880x1800@60 DRM state and compositor pixel readback passed; 50,121 compute rounds, 50,492 frame submissions, 92 display checks and zero correctness errors; SoC die peaked at 50.3 C. Verified stock recovery after each trial. An initial cap7 boot error remains unexplained; 30/60-minute endurance, CTS, gaming, suspend and permanent daily use are not yet qualified.

Selected real graphics workloads now pass native Vulkan vkmark (1349 at 800x600; 689 at 1080p) and OpenGL 4.6 glmark2 through Zink (518 at 800x600; 359 windowed / 713 offscreen at 1080p). See [benchmark methods and results](docs/FEDORA-J615-BENCHMARKS.md). These are custom selected scenes, not default suite or gaming scores.

**Start here:** [Fedora reproducibility guide](docs/FEDORA-J615-REPRODUCTION.md), [hardware results](docs/FEDORA-J615-QUALIFICATION.md), [recovery adaptation](docs/FEDORA-J615-RECOVERY.md), and [pinned source and test bundle](repro/fedora-j615-20261201/). The original Ubuntu/GNOME work below remains historical. This is an experimental source checkpoint, not an installer, and includes no raw Apple firmware, boot images, signing keys or machine-local captures.

## Historical Ubuntu state — 2026-10-26

The physical MacBook Air M3 has crossed real Compute, graphics execution, native Apple DCP/KMS display takeover, simultaneous GPU+display operation, direct GPU-produced DMA-BUF presentation, and compositor-mediated native Wayland presentation.

- **E1075** restores the exact T8122 HwDataA `+0x418c..+0x41db` block and reaches `firmware-running` with `/dev/dri/renderD128`.
- **E1076** proves correct Vulkan Compute/readback: `788 runs in 1.0 s`, `0 wrong results`.
- **E1077** proves correct Vulkan graphics/readback: `1174 runs in 1.0 s`, `0 wrong pixels`, with non-zero TA and fragment timing.
- **E1078** carries exact GPU triangle pixels to the panel through a verified CPU-copy bridge and restores the framebuffer byte-for-byte; useful, but not native scanout.
- **E1086** localizes the old simpledrm/Wayland presentation wall. GPU execution remains correct while Mutter reports `Invalid sequence for VSYNC frame info`.
- **E1091** crosses native J615 display ownership: PMP/DCP/PIODMA come up, `apple-drm` registers, `eDP-1` is connected at 2880x1800@60, and `fb0=appledrmfb`.
- **E1092** proves native display + qualified G15G runtime coexist on one boot while Vulkan Render completes `988 runs / 0 wrong pixels`.
- **E1093** removes the CPU-copy bridge: a Honeykrisp-produced DMA-BUF is PRIME-imported into `apple-drm` and made the native DCP active framebuffer, then the original framebuffer is restored.
- **E1094** proves the next layer: Honeykrisp/G15G buffers enter native Wayland/Mutter and receive real `wl_buffer.release` and `wp_presentation_feedback.presented` events while Apple DRM/DCP advances. A 10-frame FIFO run completes; a 60-frame mailbox run completes; long FIFO runs expose a pacing/liveness defect rather than a basic GPU or native-presentation failure.
- **E1095** executes the live one-session 4-leg **A1 -> B -> C -> A2** Wayland timestamp causal bracket (`runs/20261025T124557Z-b95f18fd`, boot `b95f18fd-c2f2-44cd-9a54-aeafac243186`, `RESULT.md` SHA-256 `a617c8594ba092cf01f5c4498998f6a3f7dabc27fb9da3ce49818ba2f37a9740`) and achieves a **qualified `TIMESTAMP-PATH SPLIT` (`qualified=true`)**:
  - All 4 arms (`A1`, `B`, `C`, `A2`) create identical **`3`-image** swapchains (`500x500`, `XRGB8888`, `stride=4096`, `modifier=0x0`), ruling out swapchain image count as a confounder.
  - Both passthrough controls (`A1`, `A2`) suffer multi-second stalls (`A1`: `13,546.0 ms` span, `max_steady_attach_gap_ms = 10,720.039 ms`; `A2`: `12,268.8 ms` span, `max_steady_attach_gap_ms = 10,096.041 ms`) on the exact frames where `wp_commit_timer_v1.set_timestamp` catches up to a future vblank (`target_ns - last_presented_ns = +32.8 ms`).
  - Dropping only `wp_commit_timer_v1.set_timestamp` (`Arm B`, `53/53` filtered while keeping `wp_fifo_v1` `set=60, wait=113` and `wp_presentation` `presented=50` active) eliminates the stalls completely (`1,061.2 ms` span for 60 frames = **`56.5 FPS`**, `max_steady_attach_gap_ms = 118.778 ms` at initial resize, `0` gaps `>= 50 ms` across frames 6..59). `Arm C` (`MESA_VK_WSI_DEBUG=nowlts`) completes 60 frames in `841.7 ms` (`max_steady_attach_gap_ms = 102.728 ms`). `0` GPU/DART/RTKit/DCP faults across all 4 arms (`DCP swaps` `8 -> 291`, `failed = 0`).
- **E1096** completes an offline static and dynamic execution analysis (`repro-mutter-commit-timing-stall.c` against installed `libmutter-clutter-18.so.0` and `libmutter-18.so.0` + `drivers/gpu/drm/apple/dcp.c:127`):
  1. Proves why `Invalid sequence for VSYNC frame info` logs once per boot (`vsync_warnings = A1:1 B:0 C:0 A2:0` in `E1095`) and `wp_presentation_feedback.presented` sequences advance by `+1` across stalls: `dcp_crtc_send_page_flip_event()` (`drivers/gpu/drm/apple/dcp.c:127`) hardcodes `unsigned int seq = 0`, causing Mutter (`on_presented` at `0x16bfa8..0x16c010`) to log the warning once and fall back to `presentation_sequence += 1`.
  2. Executes `libmutter-clutter-18.so.0` offline to demonstrate two `schedule_update_target_time` state-machine defects (`Bug A` at `0x67a3c` and `Bug B` at `0x67ae0..0x67b40`) that leave `fc->has_next_presentation_time = 0` or `fc->next_presentation_time_us` at the stale presentation timestamp of the preceding frame, while confirming that repairing Bugs A & B (`Test 4 PASS`) or using untimed FIFO (`Test 2 PASS`, `E1095` Arm B) eliminates all spurious idle dispatches.
- **E1097** proves the GNOME compositor itself can run on G15G through pinned Zink/Honeykrisp: repeated hardware compositor contexts, first Render before the test client, bounded FIFO60 client `rc=0`, DCP `swaps 3 -> 67`, `failed=0`, then verified Golden recovery.
- **E1098** ports the repaired J615/G15G/display stack to Linux 7.3 in an isolated worktree. Source commit `52f5d1cb8f5983131319a3083c0f1597e871a3e9` builds release `7.3.0-m3-j615-e1098+`; the source is pushed to `geocausa/linux:wip/m3-7.3-j615`.
- **E1099** closes the first 7.3 hardware gate: the physical J615 boots `7.3.0-m3-j615-e1098+`, GNOME Shell qualifies on `zink ... Apple M3 (G15G C0) (MESA_HONEYKRISP)`, Render and Compute jobs complete, FIFO60 returns `0`, DCP advances `3 -> 83` with `failed=0`, the post-baseline fatal scan is empty, and the guarded controller restores Golden and returns automatically to 7.1.6. See `docs/E1099-LINUX73-LIVE-QUALIFICATION.md`.
- **E1100** replays the E1095 `A1 -> B -> C -> A2` timestamp bracket on Linux 7.3 with matched 3-image FIFO topology and the pstate held fixed as a control. A1/A2 stall or time out, while timestamp-only suppression B and `nowlts` C complete cleanly; every post-baseline fatal scan is empty and DCP stays `failed=0`. The analyzer again returns **qualified `TIMESTAMP-PATH SPLIT`**, strongly supporting that the timed-FIFO defect is not specific to the older 7.1.x kernel lineage. See `docs/E1100-LINUX73-TIMESTAMP-ABCA.md`.
- **E1101** extends accelerated GNOME on 7.3 to 8×600-frame `nowlts` rounds (4,800 requested frames / 80.54 s client time) under one persistent Honeykrisp compositor. All clients return 0, every round advances DCP with `failed=0`, every fault delta is empty, and exact Golden recovery succeeds. See `docs/E1101-LINUX73-ACCELERATED-GNOME-ENDURANCE.md`.
- **E1102** qualifies pstate 2 / **618 MHz**: the firmware really reaches state 2, two 300-frame accelerated-GNOME rounds return 0, DCP progresses with `failed=0`, all fault deltas are empty, and exact Golden recovery succeeds. See `docs/E1102-PSTATE2-618MHZ-QUALIFICATION.md`.
- **E1103** qualifies pstate 3 / **796 MHz** under the same bounded no-temperature-feedback envelope: firmware reaches state 3, both accelerated-GNOME rounds return 0, DCP stays healthy, all fault deltas are empty, and Golden recovery is exact. See `docs/E1103-PSTATE3-796MHZ-QUALIFICATION.md`.
- **E1104** qualifies pstate 4 / **928 MHz**; **E1105** qualifies pstate 5 / **1056 MHz**. Each genuinely reaches the requested firmware state, completes two 300-frame accelerated-GNOME rounds, keeps DCP `failed=0`, produces empty post-baseline fatal scans and recovers exactly to Golden.
- **E1106** explicitly widens the T8122 experiment ceiling and qualifies pstate 6 / **1170 MHz**; **E1107** repeats the controlled step at pstate 7 / **1278 MHz**. The ordinary M3 policy remains unchanged.
- **E1108** qualifies pstate 8 / **1338 MHz**, the highest state in the current live J615 device-tree/firmware table: firmware repeatedly reports actual/current state 8, both 300-frame rounds return 0, DCP advances with `failed=0`, fatal scans remain empty, Honeykrisp GNOME stays hardware-qualified, and exact Golden recovery succeeds. See `docs/E1108-PSTATE8-1338MHZ-QUALIFICATION.md`.

### E1094 audit corrections

Independent GPT-6.1 Sol/xhigh and GPT-6 Astra reviews re-read the raw E1094 traces and corrected the initial narrative:

- the Mutter `Invalid sequence for VSYNC frame info` warning **still occurs** in E1094, including a successful short FIFO run;
- the attempted `fifo_latest_ready` comparison was **invalid** because the environment selector was rejected;
- mailbox is not a one-variable FIFO control: the inspected Wayland WSI defaults FIFO to 3 images while true mailbox requires 4, unless the actual created counts prove otherwise;
- all-images-busy/release starvation is a downstream localization, not yet the root cause;
- the strongest current hypothesis is a timed/FIFO transaction-liveness interaction: after prior work drains, a target only about one refresh ahead can be followed by release stalls of roughly 0.69 s, 1.00 s and >=2.73 s;
- raw KMS sequence `0` remains a real metadata defect, but is not proven sufficient to cause the stalls;
- Mutter itself is still software-compositing in the historical E1094 qualification path; E1097 later supersedes that limitation by directly qualifying GNOME Shell on G15G/Zink/Honeykrisp.

The FIFO60 timestamp stall is closed diagnostically (`E1095`/`E1096`) and independently reproduced on Linux 7.3 (`E1100`); native GNOME G15G compositor acceleration is proven (`E1097`), Linux 7.3 live operation is crossed (`E1099`), and bounded accelerated-desktop endurance is crossed (`E1101`). The entire current J615 firmware-table ladder has now been qualified one state at a time under the same short workload: **338, 618, 796, 928, 1056, 1170, 1278 and 1338 MHz**. 338 MHz was only the first control point, and 1338 MHz is the highest state in the current table—not a universal silicon-maximum claim. The active frontier is temperature/power telemetry, sustained/thermal qualification, suspend/resume, performance characterization and peripheral regression.

Historical E972/E974/E989-E1005 token5->token7 failures remain valid for the older failing lineage, but they are not the repaired-lineage wall.

**Operational note:** after E1108, `macmac` automatically returned to persistent Golden `7.1.6-ubuntu-m3-usbpd-gc5037a961e4d` (boot `ca57148f-281e-49ca-85ae-029c2798cf53`); verified Golden `boot.bin` is `a81993b1...`, `custom.cfg` is `cf011eee...`, no owner/one-shot/E1108 service remains, and the state-8 admission source commit `2866b256c82f5c71e5a9205f7cfcf7ab44a89460` is pushed to `geocausa/linux:wip/m3-7.3-j615`.

Start with `docs/CANONICAL-CHECKPOINT.md`, then `docs/E1094-AUDITED-PRESENTATION.md`, `docs/NEW-CHAT-HANDOFF.md` and `docs/RECENT-EXPERIMENTS.md`.
