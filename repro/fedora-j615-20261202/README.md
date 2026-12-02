# Fedora J615 — 2026-12-02 stability and WSI source checkpoint

**Research checkpoint, not an installer or upstream support announcement.**
This is a delta on [2026-12-01](../fedora-j615-20261201/), not a replacement for that base. See [qualification and limitations](../../docs/FEDORA-J615-STABILITY-20261202.md).
No Apple firmware, compiled drivers, signing keys, private crash dumps, boot images, live controller manifests or personal browser data are included.

## Reproduce sources

Verify this bundle's SHA256SUMS. Reconstruct the exact December 1 Fedora kernel and Mesa base as described in the [reproduction guide](../../docs/FEDORA-J615-REPRODUCTION.md), including the kernel full-tree fingerprint and the Mesa Clang compatibility patch. Use disposable source trees and separate output directories.

```sh
cd AirM3Gpu/repro/fedora-j615-20261202
sha256sum -c SHA256SUMS
python3 apply-verified-delta.py kernel /path/to/reconstructed/linux-j615 --verify-only
python3 apply-verified-delta.py kernel /path/to/reconstructed/linux-j615
python3 apply-verified-delta.py mesa /path/to/reconstructed/mesa --verify-only
python3 apply-verified-delta.py mesa /path/to/reconstructed/mesa
```

Each delta checks all changed source preimages before patching and verifies the postimages afterwards. Three kernel and seven Mesa files independently round-tripped to the exact tested source bytes. The kernel includes diagnostic logging without loosening submit validation and the GEM lifetime admission fix; the native Vulkan delta includes sync, timestamp and Wayland render-fence handling, and Zink retains its assertion except for the narrow actual STORE/no-resolve case. The native and Zink libraries were qualified as an isolated combined prefix. The physical kernel module was built against the matching existing kernel object tree with exact modpost exports and local signing; a fresh full build from this bundle has not been independently hardware-qualified yet.

Use the existing kernel build prerequisites/config and Mesa release options (assertions enabled), but new build/output directories and a private client prefix. A fully rebuilt combined Mesa source tree is not the same binary as the tested hybrid prefix: the lab used the qualified standalone native Vulkan library together with a separately rebuilt Zink/Gallium library and the original EGL/GLX/GBM binaries. Rebuild, test and qualify any integrated build before use.

## Recovery and desktop references

The December 1 recovery/payload reference still applies. The new guard/admission references need local adaptation, including a verified local golden hash, recovery controller, user/path names and monitoring service. They are not drop-in installation scripts. Preserve the independent return timer, watchdog and sleep inhibitor. Do not set the candidate as permanent default. The client environment generator selects the corrected prefix only for the experimental cap8 boot, while the KWin dispatcher explicitly selects the original qualified compositor prefix; stock and other users get no private graphics variables. The updated generator was exercised in the live session; a fresh boot of this exact split configuration remains unqualified.

The test references under tests/ are the actual lab scripts and selected CTS lists, with lab paths that must be adapted. Do not run the hardware runner without a working stock fallback and the guard. Generate local synthetic VP9 fixtures with FFmpeg: 12 seconds of 1280x720 at 30 fps, 8 seconds each of 3840x2160 and 2560x1440 at 30 fps, yuv420p, saved as sample.webm, sample4k.webm and sample1440.webm. For example use testsrc2 and libvpx-vp9 with row-mt enabled and CRF 32 (equivalent test inputs, not byte-identical to the original fixtures). The Firefox test uses a disposable profile and a loopback server, not personal history or real websites.

Reference guard self-test only: `python3 recovery-reference/session-guard.py --self-test` does not open the hardware watchdog. Actual watchdog expiry was not tested. Native CTS results are selected cases only, not conformance certification.
