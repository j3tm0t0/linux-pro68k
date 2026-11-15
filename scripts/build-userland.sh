#!/bin/sh
set -eu
python3 /project/scripts/patch-buildroot.py /work/buildroot
cd /work/buildroot
make O=/work/buildroot-out defconfig BR2_DEFCONFIG=/project/configs/buildroot.config
# Buildroot refuses unsafe root execution unless explicitly allowed inside container.
export FORCE_UNSAFE_CONFIGURE=1
make O=/work/buildroot-out -j8 toolchain
/project/scripts/fix-crt.sh
make O=/work/buildroot-out -j8
cp /work/buildroot-out/images/rootfs.cpio /project/artifacts/
