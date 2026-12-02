# Firefox 161.0 RDD integration — research, not a deployed patch

Local Firefox 161.0-1.fc45 aarch64. Disposable profile with loopback fixtures and unchanged RDD policy: private VA driver path could not be opened by the RDD broker. A temporary root-owned copy in the standard /usr/lib64/dri location allowed the backend to initialise far enough to enumerate devices; the broker denied /dev/media1 (and other media nodes), causing software fallback. The temporary library was removed; no installed browser or sandbox settings changed.

Upstream: https://bugzilla.mozilla.org/show_bug.cgi?id=2080696 (open/unreviewed at test time). The following attachments independently applied to the exact Mozilla FIREFOX_161_0_RELEASE source files, in order. Preserve attribution and use the upstream review process; do not deploy the broader first patch alone.

- https://bugzilla.mozilla.org/attachment.cgi?id=9682335 SHA256 f5bca5006366477caa82131a30fbb576a7d42c1d4f3fa689dbf47bf01c98ee9e
- https://bugzilla.mozilla.org/attachment.cgi?id=9686785 SHA256 ad6d148c17dc38bae1d259de3e3d7c745f02ff6a0005d77c8d43f4bac77c66be

Base source hashes: security/sandbox/linux/SandboxFilter.cpp a00f6d866eb9e3812a392534d1cb9f04c180526d11a56c38e07dff2cb3749325; broker/SandboxBrokerPolicyFactory.cpp aaa3741c356de1b3ac3eef9f8b8ba6940d72512c5319ebc30ea40286dac22d82. Postimages c7d7d1fee4ca0db0e4a035a41e7d8bb50786982e280af7876f89bd3a5e64bede and 336652b5883116065f8bcbf7cedcca0d43be3672b4820f299021398bdd908fae respectively. No full Firefox rebuild or patched-policy validation yet.

The two patches restrict media-device access to topology-linked M2M video nodes and allow four exact Request API ioctls rather than all media ioctls. On the M3, a private VA-API VP9 run traced only those four media ioctl names: G_TOPOLOGY 4, REQUEST_ALLOC 4, QUEUE 73, REINIT 73. The 60-output-frame run can decode ahead. A patched Firefox must be built, verify RDD seccomp mode 2 and camera denial, verify the correct library/device identity, hardware frames, and clean closure; do not assume upstream approval.

A separate diagnostic used a disposable profile, a network namespace with only loopback and no default route, a local synthetic clip, and a temporary RDD-only sandbox exception. Firefox reported IsHardwareAccelerated=true and used the AVD node. 720p windowed 90 frames/0 drops; 4K60 fullscreen 600/9 drops (observation ~10 s), windowed 301/16 drops (~5 s). Browser exited. This is NOT a secure production browser solution, and the exception must not be used for real browsing. Normal Firefox sandbox remains enabled. Display and GPU memory path need further pacing optimisation. Full build dependencies are not all present on lab host; no build attempted.
