# AV1 VA-API deferred-picture lifetime research candidate

Base: AsahiLinux/asahi-va-driver 60e1558f1585ebc9519843cb753e957a7cbb1373, same source and libva build prerequisites as parent checkpoint. Apply deferred-picture-lifetime.patch to a disposable base checkout and verify source-hashes.json. The patch round-tripped byte-for-byte to the three changed source files. Private candidate shared library SHA256 b977402190857df3a3e9341c2a68f795210f4873009e6a172d14006badf6b8d5. Requires the separately tested AV1 kernel bounds candidate and all_free open firmware; do not run on the original uncorrected AV1 kernel module.

## Root cause and changes

Previous AV1 tests deterministically mismatched output frames 0,1,89 (last frame matched earlier frame85). Traces showed surface reads during deferred submission and only 89 hardware submissions, even though bitstream ended in a new coded picture. A dedicated per-context picture mutex serializes deferred codec Begin/Render/End and read-triggered flush; flush and export errors are returned instead of silently ignored. Intermediate build fixed frames0/1 in six runs but not frame89. Context destruction then explicitly drains the deferred picture before streamoff and detaching surfaces. Combined fix gave six 90/90 exact matches (threads1/4, three each), including the last frame.

This is a scoped research candidate, not a comprehensive VA lifetime/locking audit. In particular review context destruction vs concurrent callers, lock ordering, flush failure lifetime, completion error handling, and correctness of the existing heuristic AV1 refresh mask for other streams. Existing V4L2 request/decode semantics and security controls are not bypassed. No changes to firmware runtime logic.

## Physical qualification

Exact FFmpeg NV12 frame hashes versus libdav1d: 540/540 original; 192/192 720p multi-keyframe; 240/240 1440p60; 240/240 4K60. Additional 720p 10-bit P010 exact60/60. Total1272/1272 AV1. VP9 690/690 through 4K60 with original kernel module/VP9 firmware, using corrected VA candidate. No targeted GPU/DART/UBSAN warnings in the candidate windows. Kernel module was loaded temporarily from correctly SELinux-labelled path and original module/VP9-only firmware restored after every trial.

Generated fixtures (8-bit):
```sh
ffmpeg -f lavfi -i testsrc2=size=1280x720:rate=30 -frames:v 96 -an -c:v libsvtav1 -preset 10 -crf 32 -g 32 -pix_fmt yuv420p 720multi.mkv
ffmpeg -f lavfi -i testsrc2=size=2560x1440:rate=60 -frames:v 120 -an -c:v libsvtav1 -preset 10 -crf 32 -g 60 -pix_fmt yuv420p 1440p60.mkv
ffmpeg -f lavfi -i testsrc2=size=3840x2160:rate=60 -frames:v 120 -an -c:v libsvtav1 -preset 10 -crf 32 -g 60 -pix_fmt yuv420p 4k60.mkv
ffmpeg -f lavfi -i testsrc2=size=1280x720:rate=30 -frames:v 60 -an -c:v libsvtav1 -preset 10 -crf 32 -pix_fmt yuv420p10le av1-10bit.mkv
```
Compare software output with hardware download as in parent README, using `-c:v libdav1d` for CPU and `-c:v av1` for hardware, `-fps_mode passthrough`, format NV12 (P010 for 10-bit). Do not use real websites during unqualified media tests. Source hashes from lab: 720multi c8335a86bcbe8fa49e2bd3b90a44838235dd0b9bc8d367e72146bca8045235da; 1440p60 72ea7d451dbb3c71eaf659d6cc21be2c0fb9ce562f89ee5a18418802b77b4905; 4k60 e099b8645af7e6158f65f2819bc3653f25221dc81a3dec974ad7ba108d8f9978.

Three unrestricted decoder-only (no output download) runs per resolution: AV1 1440p median 267.26fps vs CPU100fps, CPU time0.047s vs2.516s; 4K median125.65fps vs CPU58.14fps, CPU time0.064s vs5.042s. Clip-specific, not browser or full GPU benchmarks.

Direct GStreamer NV12 DMA-BUF to Wayland, panel on, sync=true, 5ms lateness, fullscreen: normal QoS short108/120 delivered/rendered; repeated 30s clip1592/1800 delivered/rendered. Disabling upstream QoS feedback (diagnostic only) short120/120, long1800 delivered/1799 rendered/1 dropped. CPU decode confirmed1800 expected frames. Source loop with stream copy 14 repetitions of original. No global QoS changes; investigate decoder scheduling before general use. No optical output audit. Full corpus, concurrency, endurance and browser sandbox integration still unqualified. AV1 not enabled persistently or for real browsing.
