#!/bin/bash
set -euo pipefail
D=/var/lib/hostfabric/m3-fedora-firstboot-20261201
case " $(cat /proc/cmdline) " in
 *" asahi.t8122_pstate_cap=8 m3_gpu_lab.wsi2=1 "*) exec /bin/bash "$D/wsi2-boot-stage/new/session-admit.sh";;
 *) exec /bin/bash "$D/session-admit.sh";;
esac
