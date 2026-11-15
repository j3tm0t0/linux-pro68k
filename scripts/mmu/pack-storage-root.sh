#!/bin/sh
# The source payload has already been copied read-only from its owner's volume.
# Only our own /work/storage-root is modified; this is not minbase configuration.
set -eu
root=/work/storage-root
rm -rf "$root/var/cache/apt/archives" "$root/var/lib/apt/lists" "$root/debootstrap"
m68k-linux-gnu-gcc -m68020 -Os -Wl,--build-id=none -o /project/artifacts/storage-sg /project/tests/xeij/mmu/storage-sg.c
cp /project/artifacts/storage-sg "$root/usr/bin/storage-sg"
cp /project/tests/xeij/mmu/storage-init "$root/init"
chmod 755 "$root/init"
/project/scripts/debian/pack-rootfs.sh "$root" /project/artifacts/storage-root.cpio
