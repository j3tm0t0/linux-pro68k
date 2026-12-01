#!/bin/sh
set -eu
m68k-linux-gnu-gcc -m68020 -nostdlib -static -Wl,--build-id=none -Wl,-Ttext=0x80000000 -Wl,-z,max-page-size=4096 -o /project/artifacts/mmu-elf-init /project/kernel/mmu/elf-init.S
prefix=${MMU_ARTIFACT_PREFIX:-mmu}
case "$prefix" in *[!a-zA-Z0-9-]*|'') echo "invalid MMU_ARTIFACT_PREFIX" >&2; exit 2;; esac
export MMU_INITRAMFS MMU_CONFIG
python3 - <<'PYROOT'
import os,pathlib,json
p=pathlib.Path(os.environ.get('MMU_CONFIG') or '/project/configs/mmu/x68k-mmu.config');s=p.read_text()
root=os.environ.get('MMU_INITRAMFS') or '/project/configs/mmu/initramfs.list'
s=s.replace('CONFIG_INITRAMFS_SOURCE="/project/configs/mmu/initramfs.list"','CONFIG_INITRAMFS_SOURCE='+json.dumps(root))
pathlib.Path('/work/mmu-seed.config').write_text(s)
PYROOT
cd /work/linux-7.3.4
if ! test -f arch/m68k/x68k-mmu/x68k-mmu.c; then python3 /project/scripts/mmu/patch-kernel.py "$PWD"; fi
cp /project/kernel/mmu/x68k-mmu.c arch/m68k/x68k-mmu/
python3 /project/scripts/mmu/enable-scsi.py "$PWD"
python3 /project/scripts/mmu/enable-fb.py "$PWD"
make O=/work/mmu-kernel ARCH=m68k CROSS_COMPILE=m68k-linux-gnu- allnoconfig KCONFIG_ALLCONFIG=/work/mmu-seed.config
make O=/work/mmu-kernel ARCH=m68k CROSS_COMPILE=m68k-linux-gnu- -j4 vmlinux
m68k-linux-gnu-objcopy -O binary /work/mmu-kernel/vmlinux /project/artifacts/linux-$prefix.bin
cp /work/mmu-kernel/vmlinux /project/artifacts/vmlinux-$prefix
cp /work/mmu-kernel/System.map /project/artifacts/System-$prefix.map
cp /work/mmu-kernel/.config /project/artifacts/$prefix.config
