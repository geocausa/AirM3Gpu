# Wait-error propagation candidate (not yet hardware qualified)

Apply after the parent AV1 deferred-picture-lifetime.patch. The delta round-tripped byte-for-byte against the three modified source files; see source-hashes.json. A separate Meson/Ninja build succeeded; shared-library SHA256 eb36bcad2f4be3226b63a336c3494f54c05d5a627d72b97555fa68b9d07c6cf5.

The original reuse path ignored v4l2r_sync_capture and v4l2r_wait_completed failures, as well as DMA-BUF POLLOUT wait results. This can allow overwrite despite an unfinished reference or external reader. The candidate propagates errors, checks poll readiness and error flags, aborts failed surface binding and rolls back a failed initial prepare. The completion helper rejects a target sequence not actually reached. DestroyContext propagates its wait status while still cleaning up, and DestroySurfaces does not release the failing surface after a failed readiness wait.

wait-error-mock.c contains exact extracted bodies of capture_wait_readers, capture_buffer_bind and wait_completed_locked from the candidate, with isolated stub types and fault-injection helpers. To reproduce:
```sh
gcc -O2 -Wall -Wextra -Werror -Wno-unused-variable -Wno-unused-but-set-variable wait-error-mock.c -o /tmp/wait-error-mock
/tmp/wait-error-mock
```
The warning exclusions are only for the mock's no-op logging macros. Test groups cover readiness, timeout, EINTR, error/hangup/invalid fd, unexpected readiness, unexported plane, short-circuiting failed decode/reference waits, rollback on prepare failure, successful binding, and incomplete completion counts. These are software tests, not actual fence/hardware fault injection. The live original VP9-only module/firmware remains unchanged. Hardware regression is deferred while Firefox compiles.

Outstanding review: concurrent context destruction vs readers, raw handle lifetime/locking, failed deferred submission persistence, queue partial failures, V4L2_BUF_FLAG_ERROR, and STREAMOFF errors. Do not call this a complete lifetime or security audit. Do not install this candidate generally until reviewed and physically qualified.
