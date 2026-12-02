# Hardware VP9 4K60 presentation — 2026-12-02

Generate a distinct synthetic 4K60 fixture:

```sh
ffmpeg -f lavfi -i testsrc2=size=3840x2160:rate=60 -frames:v 240 -an -c:v libvpx-vp9 -deadline realtime -cpu-used 8 -row-mt 1 -threads 6 -b:v 16M -pix_fmt yuv420p sample4k60.webm
ffmpeg -stream_loop 14 -i sample4k60.webm -c copy sample4k60-60s.webm
```

Follow the earlier VP9-only firmware admission and private VA-API environment. Compare all 240 downloaded NV12 frame hashes with CPU decode; all matched in lab. Three FFmpeg no-download runs decoded 240 frames in 2.814 s each (85.29 fps). Not universal throughput.

For the display test use the admitted cap8 KDE session, validated client Mesa environment, no competing playback, and confirm the panel DRM status is enabled and DPMS On before and throughout the run. Restore normal idle behaviour after the test. Run the GStreamer reference in that user session:

```sh
python3 wayland-test.py sample4k60.webm hw-dma 5000000 true true
```

The script's short test has a 20-second timeout; extend the bus timeout to 85 seconds for the 60-second file. Keep the existing independent GPU watchdog and thermal protection; monitor panel and die every two seconds. Three 240-frame short tests (one windowed, two fullscreen, normal 5 ms lateness and one 20 ms control) passed with zero sink drops. The 60-second fullscreen run produced 3600 buffers, 3598 rendered, 2 dropped, 30 healthy panel-on samples, peak die 35.435 C. Strict zero-drop criterion failed; no targeted kernel faults. DMA-BUF NV12 3840x2160 at 60/1 negotiated to the Wayland sink, not proof of optical output or zero copies internally. Panel is 2880x1800@60.

Initial panel-OFF controls dropped almost every frame even with unlimited lateness, so display power is a mandatory gate. CPU-copy and null GStreamer controls failed negotiation in that matrix and are not performance evidence. The decoder-only FFmpeg null test is independent. Fullscreen Firefox hardware diagnostic is documented separately. See results.json.
