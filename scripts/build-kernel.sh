#!/bin/sh
set -eu
cd /work/linux-7.3.4
if ! test -f arch/m68k/68000/x68k.c; then python3 /project/scripts/patch-kernel.py "$PWD"; fi
cp /project/kernel/x68k* arch/m68k/68000/
mkdir -p /work/kernel-out
make O=/work/kernel-out ARCH=m68k CROSS_COMPILE=m68k-linux-gnu- allnoconfig KCONFIG_ALLCONFIG=/project/configs/x68k.config
make O=/work/kernel-out ARCH=m68k CROSS_COMPILE=m68k-linux-gnu- -j8 vmlinux
m68k-linux-gnu-objcopy -O binary /work/kernel-out/vmlinux /project/artifacts/linux.bin
cp /work/kernel-out/vmlinux /work/kernel-out/System.map /work/kernel-out/.config /project/artifacts/
