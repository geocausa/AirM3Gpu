# Extended GPU and display endurance

Start from the exact qualified source and recovery setup in FEDORA-J615-REPRODUCTION.md and FEDORA-J615-RECOVERY.md. These variants are reference scripts, not a generic installer. They assume the original lab paths, user, GPU cohort and local manifest; adapt and review on verified stock only. Keep physical recovery access, AC power, a dedicated experimental desktop session and independent stock backups. Do not change any persistent KDE display policy.

## Variants

Under repro/fedora-j615-20261201/recovery-reference/:
- kde8-endurance-collect.sh and kde8-endurance-load.sh: 300 s single compute probe; pattern-endurance.py in desktop-reference.
- kde8-endurance900-collect.sh and kde8-endurance900-load.sh: 3 x 300 s probes, continuous client; pattern-endurance900.py. This initial run allowed display sleep and is not a 15-minute display-on qualification.
- kde8-display900-collect.sh, kde8-display900-load.sh, check-display900.py, and desktop-reference/pattern-display900.py: corrected 3 x 300 s display-on trial. Python requires PyQt6, dbus-python and Pillow (existing capture test). Qt frameSwapped is a frame submission heartbeat, not optical measurement.

Keep the original controller and base timer/service untouched. On **verified stock**, after checking the adapted controller, create temporary drop-ins for the timer and collector; use the exact adapted collector path. The five-minute variant uses OnActiveSec=480s, TimeoutStartSec=420s; the fifteen-minute variants use 1200s and 1100s respectively. Example of the latter:

```ini
# m3-fedora-firstboot-return.timer.d/91-endurance.conf
[Timer]
OnActiveSec=
OnActiveSec=1200s
```

```ini
# m3-gpu-kde8-collect.service.d/91-endurance.conf
[Service]
ExecStart=
ExecStart=/bin/bash /var/lib/hostfabric/m3-fedora-firstboot-20261201/kde8-display900-collect.sh
TimeoutStartSec=1100
ExecStopPost=/usr/bin/systemctl --no-block start m3-fedora-firstboot-return.service
```

Verify shell/Python syntax, systemd unit verification, original controller hash and mock tests, active effective timer setting and preflight on stock; the timer must be inactive on stock and independently active before candidate tests. Arm only after verified recovery prerequisites. The 32-second native pretest and desktop/pixel gate precede the longer workload. Preserve hard thermal cutoff 75 C, missing sensor guard, AC guard, finite and per-segment correctness gates. The corrected test requires actual active inhibition (PowerDevil can delay activation), advancing frame submissions, native CRTC scanout and backlight; it refuses inactive or stale evidence. The DCP journal must not contain display power-off during the workload. Do not daemon-reload or restart the root systemd manager during candidate operation.

On stock return, verify exact golden boot image, kernel, no pending one-shot or controller state, network and original packaged KWin. Remove only temporary drop-ins on stock, daemon-reload there, verify the base 180s timer and 140s collector restored and run preflight. Do not extend a live timer to rescue a failing trial. The timer cannot repair pre-Linux failure.

See FEDORA-J615-QUALIFICATION.md for measured results. A new external machine has not reproduced the full procedure. Longer duration, battery, gaming, CTS, suspend and daily-use stability remain unqualified.
