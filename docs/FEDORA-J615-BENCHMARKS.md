# Selected native graphics benchmarks — 2026-12-01

Physical MacBook Air M3 J615 / G15G C0, 10 GPU cores; same qualified Fedora 7.3.4 candidate and private Mesa 26.3.0-devel Honeykrisp/Zink, KWin hardware compositor. AC powered, native eDP 2880x1800@60, cap8 with dynamic thermal governor enabled, no forced clock. SoC die telemetry, not GPU junction temperature. See FEDORA-J615-REPRODUCTION.md for pinned source and recovery setup.

## Packages and commands

On verified stock Fedora, inspect the proposed transaction before installing vkmark and glmark2. The tested transaction added only vkmark-2025.01-6.20250123git2bf2ca7.fc45.aarch64, glmark2-2023.01^20250221gitcebbb63-4.fc45.aarch64 and matching glmark2-common.noarch; no other packages replaced or upgraded. RPM verification of stock Mesa/KWin and these packages passed before and after the trials.

Use the private candidate-only Mesa environment from the reproduction guide, not the system renderer. In the candidate Wayland session the selected Vulkan workloads were:

```sh
vkmark --winsys wayland --present-mode mailbox --size 800x600 \\
  -b vertex:duration=5 -b texture:duration=5 \\
  -b shading:shading=phong:duration=5 -b effect2d:duration=5 \\
  -b desktop:duration=5 -b cube:duration=5 -b clear:duration=5
```

Repeat with --size 1920x1080. The selected OpenGL workloads were:

```sh
glmark2-wayland --size 800x600 \\
  -b build:duration=5 -b texture:duration=5 -b shading:duration=5 \\
  -b bump:duration=5 -b desktop:duration=5 -b terrain:duration=5
```

Repeat at 1920x1080, then at 1920x1080 with --off-screen. The offscreen invocation still reports a windowed surface in the banner; do not interpret it as a headless test or absence of the compositor. GL uses the application's default swap mode; Vulkan explicitly uses mailbox. All tests report native Apple M3, GL 4.6 compatibility through Zink/Honeykrisp. These are selected-scene scores, not default full-suite results, not game FPS, and not physical panel refresh rate.

## Results

Vulkan (FPS from application):

| Scene | 800x600 | 1920x1080 |
|---|---:|---:|
| vertex | 1458 | 772 |
| texture | 1407 | 707 |
| shading (Phong) | 1467 | 764 |
| effect2d | 1369 | 663 |
| desktop | 1205 | 578 |
| cube | 1541 | 811 |
| clear | 996 | 532 |
| **vkmark score** | **1349** | **689** |

OpenGL (FPS from application):

| Scene | 800x600 windowed | 1920x1080 windowed | 1920x1080 --off-screen |
|---|---:|---:|---:|
| build | 709 | 491 | 1032 |
| texture | 726 | 479 | 986 |
| shading | 745 | 534 | 1042 |
| bump | 753 | 527 | 1046 |
| desktop | 126 | 91 | 121 |
| terrain | 55 | 40 | 59 |
| **glmark2 score** | **518** | **359** | **713** |

The first trial completed Vulkan scores 1324 and 680, and OpenGL 800x600 score 523. The collector then returned to stock because it incorrectly required every graphics suite to observe firmware state 8, while the light GL suite recorded a summary peak of 4 with runtime cap 8. This was a test gate refusal, not a render failure. The corrected repeat records dynamic state evidence instead of forcing maximum state. The native pretest still requires state 8. The successful repeat logged runtime cap 8 and summary peak 8 for both Vulkan suites, GL800 and offscreen GL1080; GL1080 windowed had summary peak 5. Periodic firmware summary windows can overlap suite boundaries; these are not individual scene clock measurements or proof of clock residency. The offscreen/windowed difference motivates presentation and power profiling; it does not isolate a single cause.

The repeated native 32-second pretest completed 3220 rounds in 32.007984 s. All five selected suites completed; private Mesa mappings and hardware renderer verified. 518 valid die readings 35.310–46.412 C during benchmark workloads (pretest max 47.196 C). Scoped display inhibition and periodic DPMS/backlight checks passed, no logged DCP power-off, no targeted fatal GPU/DART errors. Final 4096 compute values and 256 render pixels all correct, KWin hardware renderer unchanged. Both trials returned to verified stock; original recovery controller and timer restored. No macOS parity, gaming, CTS, or permanent daily-use qualification claimed.

## Recovery and reference scripts

Use the exact tested reference scripts under repro/fedora-j615-20261201/recovery-reference/ (kde8-bench-collect.sh and kde8-bench-load.sh) and desktop-reference/bench-inhibit.py. Adapt local paths and manifest on stock only as described in FEDORA-J615-RECOVERY.md and FEDORA-J615-ENDURANCE.md. For this variant the temporary independent return timer is 480 seconds and the collector timeout 420 seconds, with the same ExecStopPost stock-return trigger. Keep the original controller and base units unchanged. Retain the native 32-second admission gate, KDE pixel/readback gate, thermal cutoff 75 C, valid active sensor and AC checks, bounded per-suite timeouts, scoped inhibition, renderer/scene count/score/state evidence and final deterministic correctness. Remove only temporary drop-ins on verified stock and restore base 180s/140s. Never extend the live candidate deadline. Physical recovery remains necessary for pre-Linux failure. Raw logs, local identifiers and binary assets are not published.
