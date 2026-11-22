#!/bin/sh
set -eu
cd /work/linux-7.3.4
if ! test -f arch/m68k/68000/x68k.c; then python3 /project/scripts/patch-kernel.py "$PWD"; fi
cp /project/kernel/x68k* arch/m68k/68000/
mkdir -p /work/kernel-out
mode=${PRO68K_VIDEO_MODE:-19}
case "$mode" in 16|18|19) ;; *) echo "PRO68K_VIDEO_MODE must be 16, 18 or 19" >&2; exit 2;; esac
sed "s/x68k_video=19/x68k_video=$mode/" /project/configs/x68k.config > /work/kernel-seed.config
case "${PRO68K_STORAGE_PROFILE:-ext2}" in
 baseline) ;;
 ext2) cat /project/configs/storage/ext2.kernel.config >> /work/kernel-seed.config ;;
 *) echo "PRO68K_STORAGE_PROFILE must be baseline or ext2" >&2; exit 2 ;;
esac
# The one SCSI ID Linux may write (#79). 0 keeps every target read-only;
# ID 0, the Human68k boot disk, can never be chosen.
wid=${PRO68K_SCSI_WRITE_ID:-4}
case "$wid" in
 0) ;;
 [1-6]) sed -i "s/rdinit=\\/init\"/rdinit=\\/init x68k_scsi_write_id=$wid\"/" /work/kernel-seed.config ;;
 *) echo "PRO68K_SCSI_WRITE_ID must be 0 (none) or 1-6" >&2; exit 2 ;;
esac
# PRO68K_DIAG=1 adds boot milestones, interrupt counts and printk times (#44).
if [ "${PRO68K_DIAG:-0}" = 1 ]; then printf 'CONFIG_X68000_DIAG=y\nCONFIG_PRINTK_TIME=y\n' >> /work/kernel-seed.config; fi
make O=/work/kernel-out ARCH=m68k CROSS_COMPILE=m68k-linux-gnu- allnoconfig KCONFIG_ALLCONFIG=/work/kernel-seed.config
make O=/work/kernel-out ARCH=m68k CROSS_COMPILE=m68k-linux-gnu- -j8 vmlinux
m68k-linux-gnu-objcopy -O binary /work/kernel-out/vmlinux /project/artifacts/linux.bin
cp /work/kernel-out/vmlinux /work/kernel-out/System.map /work/kernel-out/.config /project/artifacts/
