# Fedora J615 / M3 GPU reproducible checkpoint — 2026-12-01

**Experimental research, not an installer or upstream Asahi support announcement.** This is the source and qualification path used on a physical 15-inch M3 MacBook Air (J615/T8122, G15G C0, 10 GPU cores), Fedora Asahi Remix 45 KDE prerelease. The firmware ABI reference is macOS 14.8.3 / 23J220. Other models, other GPU core masks, and other firmware combinations are not qualified by these results. Keep a known-working OS and a tested physical recovery route. An automated Linux recovery timer cannot repair a failure before Linux starts.

The preceding Ubuntu/GNOME E1108 checkpoint remains historical evidence, not the Fedora build base. This checkpoint preserves **the source inputs, exact source fingerprints, offline composition, deterministic tests and the recovery reference**. It does not redistribute Apple firmware, firmware extractions, raw capture logs, keys, calibration dumps, machine UUIDs, installed binaries, initramfs or boot images. The source patch includes previously public, licensed driver code from the research lineage; the G15S generated board template already exists unchanged at the pinned public Linux commit and is not a newly captured unit-specific dump. The J615 path uses the local machine's ADT/firmware handoff.

## 1. Exact sources and build prerequisites

Clone the canonical checkpoint and use a separate scratch workspace. Do not build in or overwrite the running kernel tree.

```sh
git clone https://github.com/geocausa/AirM3Gpu.git
cd AirM3Gpu
export REPRO="$PWD/repro/fedora-j615-20261201"
cd "$HOME"
mkdir -p m3-fedora-lab
cd m3-fedora-lab
export LAB="$PWD"
(cd "$REPRO" && sha256sum -c SHA256SUMS)
```

Install Fedora's native aarch64 compiler/build stack and headers (on the matching distribution release): git, make, clang/LLVM/lld, Rust + rust-src and bindgen, kernel build prerequisites including bc, bison, flex, elfutils-libelf-devel, openssl-devel, dwarves/pahole, device-tree-compiler, cpio, dracut, patch, xz, zstd, python3, pkgconf, Meson, Ninja, Vulkan loader development headers, Vulkan tools, glslang, libdrm-devel, libglvnd-devel, Wayland/X11 development headers, Mako and the Mesa build dependencies. Resolve missing dependencies via Fedora packages, never by replacing system graphics. Qualified toolchain: Clang/LLVM 23.1.6, Rust 1.100.0, bindgen 0.72.1, Meson 1.12.1, Ninja 1.13.2, Mesa 26.3.0-devel, KWin 6.8.3. The exact Fedora build is a moving prerelease; newer toolchains are not an equivalent test.

### Kernel

Obtain Fedora's exact **kernel-7.3.4-401.asahi.fc45.src.rpm** from Fedora's Asahi package archive / Koji. Verify the distribution signature against a trusted Fedora signing key, and compare SHA-256:

```text
ae1f42e37a46e324cf35b998b69c09db8eede0bbc86a4a18b591173f67c30218  kernel-7.3.4-401.asahi.fc45.src.rpm
```

Extract the SRPM in a disposable directory, extract linux-7.3.4.tar.xz, apply the distribution patch patch-7.3-redhat.patch to its source tree. The fingerprint gate below is authoritative; if the SRPM preparation differs, inspect the spec and stop until it matches (do not skip the fingerprint). The original roundtrip matched all 96,549 candidate paths exactly.

```sh
mkdir "$LAB/srpm"
cd "$LAB/srpm"
rpmkeys --checksig "$LAB/kernel-7.3.4-401.asahi.fc45.src.rpm"
rpm2cpio "$LAB/kernel-7.3.4-401.asahi.fc45.src.rpm" | cpio -idm
tar -xf linux-7.3.4.tar.xz -C "$LAB"
cd "$LAB/linux-7.3.4"
patch -p1 < "$LAB/srpm/patch-7.3-redhat.patch"
python3 "$REPRO/verify-kernel-tree.py" baseline "$PWD"
cd "$LAB"
cp -a linux-7.3.4 linux-j615
cd linux-j615
gzip -dc "$REPRO/kernel/fedora-7.3.4-j615.patch.gz" | patch -p1
python3 "$REPRO/verify-kernel-tree.py" candidate "$PWD"
mkdir -p "$LAB/kernel-build"
gzip -dc "$REPRO/kernel/fedora-j615.config.gz" > "$LAB/kernel-build/.config"
make O="$LAB/kernel-build" ARCH=arm64 LLVM=1 olddefconfig
make -j4 O="$LAB/kernel-build" ARCH=arm64 LLVM=1 Image modules dtbs
make O="$LAB/kernel-build" ARCH=arm64 LLVM=1 kernelrelease
```

Expected release: 7.3.4-m3-fedora734-port-probe. The tested kernel used an uncompressed ARM64 Image (not the later separately generated zboot image), 16 KiB pages, DRM_ASAHI=m, DRM_ASAHI_M3_T8122=y, DRM_APPLE=m, and local module signing. Build keys must be generated locally, not shared. Source hash gates are before building; generated files change the tree. The saved full config is exact. Kernel binary and module signatures can differ with toolchain, timestamp and generated keys; do not treat a differing binary as the previously qualified image. The exact tested J615 DTB hash is in the artifact fingerprints below.

The Fedora delta is 283 changed/added/removed paths, with no non-text delta; it preserves the Fedora transport/PMGR cohort and introduces the T8122 GPU handoff, J615 PMP gate and DCP guards. The corresponding prior public implementation baseline is geocausa/linux:wip/m3-7.3-j615 at 29a7524f52da1c44246493bf1f38f870c061b9df (not the Fedora source base). The archived Fedora patch is the authority for this release.

### m1n1

Use public upstream AsahiLinux/m1n1 at 5e3a756398bfe50189a1018ff2b876d61d395c08 (v2.0.1 lineage). The Fedora m1n1-2.0.1-1.fc45 SRPM source comparison matched 200 source files with the upstream release; the cached Koji SRPM had valid digests but no signature, so use the pinned public Git source. Do not install an unreviewed stage1.

```sh
cd "$LAB"
git clone https://github.com/AsahiLinux/m1n1.git
cd m1n1
git checkout --detach 5e3a756398bfe50189a1018ff2b876d61d395c08
git submodule update --init --recursive
python3 "$REPRO/restore-m1n1-source.py" "$PWD"
# Use the matching Clang/LLVM and aarch64-unknown-none-softfloat Rust target.
make -j4 USE_CLANG=1 ARCH=aarch64-linux-gnu- TOOLCHAIN=/usr/bin/ LLDDIR=/usr/bin/
sha256sum build/m1n1.bin
bash tests/run-kboot-gpu-g15.sh
bash tests/run-t8122-full-start.sh
bash tests/run-t8122-gpu-diagnostics.sh
```

The lab's independent clean source reconstruction reproduced 537 source files and the stage2 binary byte-for-byte. The reviewed tests passed 75 G15 scenarios, 25 full-start controls plus existing-vote refusal and read-path preservation. The build tag was v2.0.1-dirty; preserve the pinned version and matching toolchain. If an exact hash fails, investigate rather than override the payload builder. Rust target dependencies must be locally installed or reproducibly vendored using the upstream lock file.

### Mesa / Honeykrisp

Use the omacom/mesa integration/aurora source at 7c86130d26cecd50c7af1ac01ff3fa1705d58045 (tree 69da2259984021b4befdacc716c8b8fbb21c8e08), with the included Clang narrowing compatibility patch. The tested private installation used GLVND **enabled**; the first non-GLVND build could run native Vulkan but did not integrate with system KWin.

```sh
cd "$LAB"
git clone https://github.com/omacom/mesa.git
cd mesa
git checkout --detach 7c86130d26cecd50c7af1ac01ff3fa1705d58045
gzip -dc "$REPRO/mesa/clang-narrowing.patch.gz" | git apply --check -
gzip -dc "$REPRO/mesa/clang-narrowing.patch.gz" | git apply -
CC=clang CXX=clang++ meson setup "$LAB/mesa-build" \\
  --prefix="$LAB/mesa-glvnd-prefix" --libdir=lib --buildtype=release \\
  -Db_ndebug=false -Dgallium-drivers=asahi,zink,softpipe \\
  -Dvulkan-drivers=asahi -Dplatforms=x11,wayland -Dglx=dri \\
  -Degl=enabled -Dgbm=enabled -Dglvnd=enabled -Dllvm=enabled \\
  -Dbuild-tests=true -Dtools=asahi,drm-shim -Dmesa-clc=enabled \\
  -Dprecomp-compiler=enabled -Dvideo-codecs= -Dgallium-va=disabled \\
  --wrap-mode=nofallback
ninja -C "$LAB/mesa-build" -j4
meson test -C "$LAB/mesa-build" --print-errorlogs
meson install -C "$LAB/mesa-build"
```

Build/run only against the private prefix. The lab passed 92 Mesa CPU/shim tests, 38 kernel-side CPU tests and 18 matching kernel/Mesa ABI facts. Those are offline checks, not Vulkan CTS. Do not replace distro Mesa or change a global linker search path.

### Build native validation clients

```sh
cp -a "$REPRO/tests" "$LAB/tests"
"$LAB/tests/build.sh"
```

Smoke: 4096 correct compute values, 256 correct clear pixels, selected device must be Apple M3 (not CPU). The compute shader and both C clients are included; the thermal-probe subdirectory has the exact separate 1,048,576-thread workload. Generated SPIR-V and executables are built locally.

## 2. Offline boot payload and recovery gate

Before making any live boot change, save your original boot.bin, GRUB configuration/environment, stock BLS entry, stock vmlinuz and initramfs outside the boot partitions, and obtain an independently accessible copy. Confirm physical startup/recovery access and a working stock OS. Connect AC, ensure sufficient disk space, network access and no active critical jobs. The remote lab's early Linux recovery and independent 180-second return timer succeeded repeatedly; the first cap7 attempt nevertheless had an early boot error, so they are not a substitute for physical recovery.

The original distribution payload contains a stock m1n1 prefix (including distro logo), 51 DTBs and compressed U-Boot. The candidate uses the new stage2, replaces only J615 DTB index 40, preserves all other 50 DTBs and exact compressed U-Boot bytes, then appends explicit J615 GPU/power/DCP opt-ins. Do **not** copy another machine's boot image, board data or firmware.

The following script is deliberately offline and refuses nonmatching inputs or live boot destinations. It was tested to recreate the exact candidate binary from local inputs. If your original distro payload hash or rebuilt stage2/DTB differs, stop: you are outside this exact validated cohort and need an independently reviewed adaptation.

```sh
# Copy from your own verified stock installation, not a downloaded boot image.
sudo cp /boot/efi/m1n1/boot.bin "$LAB/stock.boot.bin"
sudo chown "$(id -u):$(id -g)" "$LAB/stock.boot.bin"
python3 "$REPRO/build-boot-payload.py" \\
  --stock "$LAB/stock.boot.bin" --stock-prefix /usr/lib/m1n1/m1n1.bin \\
  --stage2 "$LAB/m1n1/build/m1n1.bin" \\
  --j615-dtb "$LAB/kernel-build/arch/arm64/boot/dts/apple/t8122-j615.dtb" \\
  --output "$LAB/candidate.boot.bin"
```

Expected SHA-256 reference fingerprints (from the tested lab, not downloadable binaries):

| Input / artifact | SHA-256 |
|---|---|
| stock stage2+DTBs+U-Boot payload | 3781d6d2997bc083512724794d9200052b036c446ad808b51a12fcf7743d879b |
| clean candidate m1n1 stage2 | fb60a99fd9486bd7ad8dce7736f0c832f38fc9aa5ad0f38de1b55827508d4d9d |
| candidate J615 DTB | e5e8ba3e8149151ff591e005baf1ee97322f8385392f4514a80c57e888599895 |
| complete candidate payload | ceec0058d241a624433876f7ac9f786c084e702daf9d3c356894208396e622ec |
| tested ARM64 Image | 4726ab766266afec47b0f20989453e46ce6ab1218b4d52c5aac28e2173c66fbb |
| tested config | 768bd17427b622158e3c034552619a5e28ad196a915b0aa1e1cf1a19ef227d1d |
| tested local initramfs (reference only) | 9d277e1e76421eadf6acd85b00b5ddf3f9fd8c49923e081ba7fb471eb915cca8 |

### How the lab staged a one-shot boot

The complete previously exercised controller and unit sources are in recovery-reference/; the 15 mock rollback tests run with `python3 test_controller.py` from that directory. **These are reference copies, not a generic drop-in installer.** Paths, username/UID, local connectivity service, mount UUIDs, persistent stock entry, candidate entry, and local hashes must be bound to your own machine. The original live manifest and BLS entry are not public. See [recovery adaptation](FEDORA-J615-RECOVERY.md) for the manifest schema, staging and checks.

Install the separate kernel and modules alongside—not over—the stock release, generate a local dracut initramfs for that exact candidate release, pin all inputs, and review the manifest. The controller creates the candidate BLS one-shot only after stock preflight and expiry protections pass; it writes the candidate ESP payload last. On entry to Linux it restores stock ESP and clears one-shot before any GPU load. The timer is independent of the test process; do not daemon-reload during a candidate boot. Never simply replace boot.bin and reboot. Do not arm until physical recovery and an independent stock copy are available.

## 3. Physical qualification procedure

Boot cap 1 first with `asahi.t8122_start=1 asahi.t8122_pstate_cap=1` and multi-user.target. Confirm the admission line and native Apple M3 Vulkan device. Use a non-root graphics test user in render/video groups with private Mesa:

```sh
export MESA="$LAB/mesa-glvnd-prefix"
export VK_DRIVER_FILES="$MESA/share/vulkan/icd.d/asahi_icd.aarch64.json"
export LD_LIBRARY_PATH="$MESA/lib"
vulkaninfo --summary
cd "$LAB/tests"
timeout -k 2 15 ./smoke
timeout -k 2 15 ./render
```

Verify all 4096 values and 256 pixels (wrong=0). Confirm actual firmware state, GPU render node, network, kernel logs and valid active die telemetry. Do not advance if any correctness test, thermal reading, actual state observation or exact stock recovery fails. The perf-collect.sh reference tests each state 2–8 separately on a fresh one-shot boot using probe 32 20; it samples active die at ~0.3 s, aborts at >=75 C or if active readings disappear for >5 s after 8 s warmup. It verifies admission, return timer and stock hash before running. Use the thermal governor; do not use off/hold. Safe initial/fallback cap is min(requested cap,5), above 5 requires fresh plausible active SoC die feedback. The governor raises one state at a time with die <=70 C, lowers at >=80 C and falls back at >=88 C or stale/invalid reading. The external lab threshold 75 C is deliberately more conservative. We observed 8->5 on invalid idle readings.

Each stage must return to verified stock before the next cap. A state-7 first attempt returned directly to stock with a PMU boot error, no candidate journal. A single unchanged retry passed; cause remains unknown. No blind reboot loop.

## 4. KDE hardware acceleration

Use the private GLVND Mesa prefix and candidate-only environment generator/dispatch in desktop-reference/. Adapt the absolute paths and UID after review. Set LD_LIBRARY_PATH, LIBGL_DRIVERS_PATH, GBM_BACKENDS_PATH, __EGL_VENDOR_LIBRARY_FILENAMES, VK_DRIVER_FILES, MESA_LOADER_DRIVER_OVERRIDE=zink and QSG_RHI_BACKEND=opengl only for the experimental kernel/user. Stock must remain untouched.

Packaged KWin has CAP_SYS_NICE and enters secure-exec, ignoring LD_LIBRARY_PATH; the lab used **root-owned capability-free copies** of KWin and its wrapper in a private libexec path, with a candidate-gated dispatch and systemd user-service ExecStart override. Do not strip the capability from the packaged binary. Verify that the stock dispatch takes the original wrapper, and the stock environment generator is silent. Review the provided scripts, permissions and SELinux labels. The collector launches graphical.target after native cap8 qualification, confirms hardware renderer via qdbus-qt6 org.kde.KWin /KWin supportInformation, private mapped Vulkan/EGL/GBM libraries, and native DRM state. It renders the included full-screen animated Qt pattern and counts four expected colour regions at 2880x1800. Use full-screen capture, not active-window capture (the latter selected the wrong window in one trial). Screenshots stay local; delete after counting. This is compositor readback plus DRM state, not independent optical panel validation.

The original combined collector runs a 60-second native Vulkan workload alongside the animated Qt client, with the same temperature/timeout guard and verifies the concurrent-only firmware journal and KWin renderer afterwards. A complete run must fit within the original 180-second return deadline. If there is insufficient time, skip the workload and recover. Stock return must verify the original boot image, stock entry, no pending next_entry/controller state, original KWin and network.

### Extended display-on endurance

See the [endurance reference](FEDORA-J615-ENDURANCE.md) for the tested five-minute and segmented fifteen-minute variants, scoped display inhibition, frame and scanout verification, and temporary recovery deadlines. The original 60-second collector and 180-second timer remain the default reference. Never lengthen a live candidate timer.

### Selected graphics benchmarks

See [benchmark method and reference scripts](FEDORA-J615-BENCHMARKS.md) for the package versions, exact selected workloads and independent eight-minute return deadline.

## 5. Evidence and honest limits

See [Fedora qualification](FEDORA-J615-QUALIFICATION.md) for exact numerical results and unresolved issues. A nominal state-8 1338 MHz is the top state of this table, not a measured physical clock nor universal silicon maximum. Thermal readings are from SoC die sensor, not an independent GPU junction sensor. This is one physical unit and bounded trials. No daily-use, suspend/resume, gaming, Vulkan CTS, long-duration thermal, optical panel or broad M3-family qualification is claimed.

Source-tree and stage2 roundtrips were independently reproduced on the lab machine. The public reproduction instructions and offline payload composer have been assembled from those inputs; a new outside machine has not yet completed an independent end-to-end run. Report exact deviations and stop at failed gates.
