# Recovery adaptation — Fedora J615 experimental boot

**Do not run the reference controller unchanged on an unrelated installation.** It was written for one lab machine, with fixed paths, user, connectivity check and manifest. It contains no live manifest or machine identifiers. It is provided to enable review and adaptation, not as an unattended installer. Physical recovery is mandatory; pre-Linux failures cannot be caught by a Linux timer.

1. On verified stock Fedora, copy the original boot.bin, GRUB config/environment, stock BLS, stock kernel/initramfs to independently accessible storage and verify hashes. Verify charger, mounts, free space, remote connection and physical recovery. Do not proceed if your stock boot cannot be reproduced.
2. Build the candidate with a unique release; install the modules to a separate release directory with local signing, use depmod for that release, install the matching uncompressed Image separately in /boot and build a local initramfs using dracut --kver for the candidate release. Do not alter the stock entry or run a package helper that changes the default. Verify all installed hashes, including the modules tree; retain separate copies in a root-owned control directory (0700).
3. Adapt the controller's ROOT and unit paths coherently; adapt its test user, private Mesa and local connectivity service (the original requires hostfabric-agent), and the reference collectors' fixed paths and hash pins. Keep the checks, atomic replacement, rollback logic, expiry, timeout and all thermal gates intact. Keep the controller root-owned and never execute a user-writable controller. Review SELinux labels. Run the 15 mock tests before and after adaptation; never use a real boot asset for a mock.
4. Create a local manifest.json (not committed). The controller expects these keys:

```json
{
  "stock_release": "exact uname -r on stock",
  "release": "7.3.4-m3-fedora734-port-probe",
  "stock_entry": "existing saved_entry from grub2-editenv",
  "entry": "unique candidate BLS identifier without .conf",
  "boot_uuid": "local /boot filesystem UUID",
  "esp_uuid": "local /boot/efi filesystem UUID",
  "stock_files": {"/boot/grub2/grub.cfg": "sha256", "/boot/loader/entries/LOCAL-STOCK.conf": "sha256", "/boot/vmlinuz-LOCAL-STOCK": "sha256", "/boot/initramfs-LOCAL-STOCK.img": "sha256"},
  "hashes": {"boot.bin.golden": "sha256", "boot.bin.candidate": "sha256", "vmlinuz": "sha256", "initramfs.img": "sha256", "entry.conf": "sha256"},
  "module_source": "local staged candidate module directory",
  "smoke_dir": "local native test executable directory",
  "icd": "absolute path to private asahi_icd.aarch64.json",
  "module_hashes": {"relative/module/path": "sha256"}
}
```

The actual module_hashes maps *every* regular installed candidate module/metadata file to its SHA-256; do not omit it. Pin symlink targets separately during local review; do not hash or export signing keys. Derive mount UUIDs using findmnt -n -o UUID -T /boot and /boot/efi, never use someone else's UUID. Check grub2-editenv /boot/grub2/grubenv list, verify saved_entry is stock and next_entry is absent. Place the five pinned inputs in ROOT. Create entry.conf by taking the stock BLS root/options appropriate to the local machine, changing only title/version/linux/initrd to the exact candidate paths, and adding `systemd.unit=multi-user.target panic=15 oops=panic asahi.t8122_start=1 asahi.t8122_pstate_cap=1`. Keep existing root/subvolume settings; remove conflicting options. Do not install the candidate BLS directly; the controller installs it at arm time.

5. Install adapted restore/test/return service and return timer definitions to /etc/systemd/system. Verify with systemd-analyze verify; daemon-reload only while stock. The controller's check action must report ready=true with the local pinned stock and candidate hashes, exact stock kernel, no existing candidate entry/state or pending next_entry. Review the arm operation and fail-safe locally. Do not proceed on any refusal.
6. Only on a physically recoverable, idle machine and with explicit operator approval: the controller's arm action sets a five-minute expiry in the current boot, enables recovery units, verifies the golden copy, installs the candidate BLS, sets one-shot, then atomically installs the candidate boot payload last. If dispatch fails, allow expiry to restore. Never perform manual partial EFI/GRUB writes or a blind repeat. Reboot once; immediately on Linux entry the early service restores original ESP payload and removes one-shot/BLS before test workload; original 180-second timer remains active. If candidate boot never enters Linux, use your physical recovery route. If the original payload is unknown, the controller refuses overwriting it.
7. After every candidate: verify stock uname, original golden boot.bin and stock file hashes, saved_entry, absent next_entry and state.json, connectivity, and stock KWin. Run check again. For cap escalation, preserve local cap1 manifest/entry backups and prepare-cap.py's pinning semantics, substituting only the local controller/base hashes and changing the cap argument; no boot files change during preparation. Require actual firmware state, correct compute/render and thermal gate PASS before advancing. Never restart the root systemd manager/reload units on a candidate.
8. Desktop isolation: copy packaged KWin and wrapper to root-owned private executable location, do not modify packaged KWin or capabilities; use adapted desktop-reference files gated on exact candidate release/UID/cap. Configure a dedicated local test Plasma login session, no sensitive applications. Verify systemd user drop-in is readable (0644), script files executable (0755), and stock generator silent. Use the full-screen pattern and only retain color counts. Verify stock fallback before calling it qualified.

The scripts are the recorded implementation; this document describes the adaptation contract. An automated cross-machine installer has not been validated; local assembly of the manifest and hardware admission is an explicit operator responsibility.
