#!/bin/sh
set -eu
case "${PRO68K_STORAGE_PROFILE:-ext2}" in
 baseline) cp /project/configs/buildroot.config /work/buildroot-seed.config ;;
 ext2)
  sed -e 's/^# CONFIG_SYNC is not set/CONFIG_SYNC=y/' \
      -e 's/^# CONFIG_SHA256SUM is not set/CONFIG_SHA256SUM=y/' \
      -e 's/^# CONFIG_VI is not set/CONFIG_VI=y/' \
      -e 's/^CONFIG_FEATURE_VI_MAX_LEN=0/CONFIG_FEATURE_VI_MAX_LEN=1024/' \
      -e 's/^# CONFIG_FEATURE_VI_\(COLON\|YANKMARK\|SEARCH\|DOT_CMD\|READONLY\|SETOPTS\|SET\|WIN_RESIZE\|UNDO\) is not set/CONFIG_FEATURE_VI_\1=y/' \
      /project/configs/busybox.config > /work/busybox-ext2.config
  sed 's|BR2_PACKAGE_BUSYBOX_CONFIG=.*|BR2_PACKAGE_BUSYBOX_CONFIG="/work/busybox-ext2.config"|' \
      /project/configs/buildroot.config > /work/buildroot-seed.config ;;
 *) echo "PRO68K_STORAGE_PROFILE must be baseline or ext2" >&2; exit 2 ;;
esac
python3 /project/scripts/patch-buildroot.py /work/buildroot
cd /work/buildroot
make O=/work/buildroot-out defconfig BR2_DEFCONFIG=/work/buildroot-seed.config
# Buildroot refuses unsafe root execution unless explicitly allowed inside container.
export FORCE_UNSAFE_CONFIGURE=1
make O=/work/buildroot-out -j8 toolchain
/project/scripts/fix-crt.sh
make O=/work/buildroot-out -j8
cp /work/buildroot-out/images/rootfs.cpio /project/artifacts/
