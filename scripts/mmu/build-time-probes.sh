#!/bin/sh
# Dedicated container only. Preserve the original #59 root archive unchanged.
set -eu
root=/work/sleep-probe-root
if test -e "$root"; then echo 'probe root exists; choose a fresh environment' >&2; exit 1; fi
for name in time-probe32 time-probe64 sleep-probes-root.cpio sleep-probes-root.cpio.gz; do
 p=/project/artifacts/$name
 if test -e "$p" || test -L "$p"; then echo "output exists: $p" >&2; exit 1; fi
done
mkdir "$root"
cd "$root"
zcat /project/artifacts/debian-disk-tools-v2.cpio.gz | cpio -idm --quiet
for bits in 32 64; do
 flags=
 if test "$bits" = 64; then flags='-D_TIME_BITS=64 -D_FILE_OFFSET_BITS=64'; fi
 m68k-linux-gnu-gcc -Wall -Wextra -m68020 -Os $flags -Wl,--build-id=none \
  -o /project/artifacts/time-probe$bits /project/tests/xeij/mmu/time-probe.c
 cp /project/artifacts/time-probe$bits "$root/usr/bin/"
done
/project/scripts/debian/pack-rootfs.sh "$root" /project/artifacts/sleep-probes-root.cpio
