#!/bin/sh
# Run inside the assigned container after building the matching userland toolchain.
set -eu
: "${PRO68K_BASE_ROOTFS:=/project/artifacts/rootfs-base.cpio}"
cc=/work/buildroot-out/host/bin/m68k-linux-gcc
"$cc" -m68000 -msep-data -fno-store-merging -fno-builtin -Os -Wall -Wextra \
 -static -Wl,-elf2flt=-r -o /project/artifacts/scsi-write-test /project/tests/scsi/write-test.c
mkdir -p /work/scsi-write-rootfs
cd /work/scsi-write-rootfs
cpio -id < "$PRO68K_BASE_ROOTFS"
cp /project/artifacts/scsi-write-test sbin/
find . -print0 | cpio --null -o -H newc > /work/buildroot-out/images/rootfs.cpio
cp /work/buildroot-out/images/rootfs.cpio /project/artifacts/rootfs.cpio
