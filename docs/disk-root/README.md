# ROM boot into an MMU Linux SCSI disk root

Issue #60 boots from the ROM into the standalone SCSI0 IPL, a relocated MC68060
stage2, normal CONFIG_MMU=y Linux, and an actual SCSI ID1 ext2 root. No FD, HFS,
Human68k, debugger RAM injection or external initrd is used in this test.
The initial userland is the authenticated but **unconfigured GNUtools seed**
from #55, not a completed Debian minbase. Configured minbase is prepared by #59
and integrated separately under #58.

## Kernel and handover

`configs/mmu/x68k-mmu-disk-root.config` selects the existing SCSI/ext2 MMU
profile but sets `CONFIG_INITRAMFS_SOURCE=""`. It deliberately does not embed
the earlier ELF `/init`. The kernel therefore takes the block-root mount path;
it does not merely accept a root= argument while continuing in an initramfs.
`CONFIG_DEVTMPFS_MOUNT=y` mounts /dev after the real block root is installed.

The stage2's default/initrd-present path is unchanged byte for byte relative to
the known ROM-booted #50 payload when supplied the same kernel/rootfs. With
`HAVE_INITRD=0`, the initrd copy loop is absent (no zero-count underflow), no
BI_RAMDISK record is emitted, and the serial message explicitly says no initrd.
CPU/FPU/MMU and the two RAM chunks remain standard m68k bootinfo. Both builders
verify the linked ELF's embedded kernel/initrd bytes and bootinfo against the
actual input, not just nominal file lengths.

The actual zero-initrd bootinfo tags are1,2,3,4,5,5,7,0; linked initrd length0,
relocated code448bytes. The initrd-present legacy stage2 is SHA256
`a30458b1deae6aa7f87aefd44080f259fa0915b31dc036948b5f800c9b2c9d65`,
identical to the previously booted binary. An initial legacy comparison observed
only1048576 embedded bytes from an1886604-byte copied input; stable-input
recompilation matched. The new exact-byte check rejects this situation before
a media image is created; we do not infer an OS/cache cause from that observation.

Kernel arguments are:

```text
console=ttyX0,78125 loglevel=8 root=/dev/sdb rootfstype=ext2 rootwait rw init=/sbin/pro68k-init x68k_scsi_write_id=1
```

The builder rejects empty/non-ASCII/NUL/CR/LF/over255-byte command lines, empty
explicit initrd files, oversized kernel/bootinfo and payload/relocation overlap.
Its outputs and manifests are new files; existing paths and symlinks are refused.

## Common disk init protocol

[The wrapper](../../tests/xeij/mmu/disk-root-init) is installed as
`/usr/sbin/pro68k-init` inside the owned root copy (guest `/sbin/pro68k-init`
through usrmerge). Host installation resolves usr/sbin inside the seed root and
rejects an escaping directory or a symlink at the init destination. It does not
write through the guest's absolute /sbin symlink into the host filesystem.

The wrapper mounts proc/sys, checks console and ttyX0 character devices,
reopens fd0/1/2 on actual ttyX0, displays real mounts/glibc and execs Debian dash.
The seed must contain /dev as a directory; devtmpfs provides console c5,1 and
ttyX0 c204,240. A full system init is not required for this CLI milestone.
The shell still reports no job control, as no getty/controlling-session setup is
performed. This is not described as a full Debian multiuser startup.

## Owned environment and reproduction

The dedicated worktree is `debian-root-boot`, container/volume
`pro68k-debian-root-boot`, TCP54382. The kernel tree and seed root were copied
read-only from our prior `pro68k-mmu-storage` volume into the new volume; this
is not an empty-source-volume clean reproduction. The copied seed's Debian
signature/package provenance is [the #55 payload manifest](../mmu-storage/payload-source.json). Only the new copy
receives the disk-init wrapper.

```sh
scripts/docker-exec.sh env MMU_CONFIG=/project/configs/mmu/x68k-mmu-disk-root.config \
  MMU_ARTIFACT_PREFIX=mmu-root /project/scripts/mmu/build-kernel.sh
scripts/docker-exec.sh python3 /project/scripts/mmu/make-root-disk.py \
  --source /work/root-seed --output /project/artifacts/gnu-root-wrapper-id1.hds
scripts/docker-exec.sh python3 /project/scripts/mmu/build-root-media.py \
  --output /project/artifacts/mmu-root-final-id0.hds
XEIJ_HOME=/path/to/xeij python3 tests/xeij/mmu/test-disk-root.py
# Sequential short live serial GUI and corrupt-IPL proof:
XEIJ_HOME=/path/to/xeij python3 tests/xeij/mmu/test-disk-root.py --gui
XEIJ_HOME=/path/to/xeij python3 tests/xeij/mmu/test-disk-root.py --bad
```

All disks are newly generated: SCSI0 is8MiB and ID1 is128MiB whole-disk ext2,
with the XEiJ header only in ext2's reserved boot-block bytes. No existing disk
or partition is altered. The stage2 still loads into0x100000, relocates code to
0xb00000/stack0xbf0000, copies Linux to0x1000 and bootinfo to linked_end0x22c000.
The original #50/#55 media and volumes remain untouched.

XEiJ is060turbo/MC68060/75MHz/base12MiB/local128MiB, SCC-A78125bps8N1. The test
adapter only powers the machine, reads state and calls official quit; it never
loads RAM or changes guest registers. Firmware retains768×512/about31.5kHz;
this MMU kernel's console remains serial-only. No physical-machine success or
MMU framebuffer/keyboard support is claimed.

## Verified result and saved evidence

The two headless boots use independent XEiJ processes. The real stream reports
`VFS: Mounted root (ext2 filesystem) on device 8:16` and pivot into the new root.
PID1 is `/sbin/pro68k-init`, then genuine Debian dash/glibc2.43-7 on disk.
`/proc/self/mountinfo` identifies8:16 as `/` and ext2, rather than a mounted
subdirectory inside an initramfs. Both runs read the same root-file proof SHA256
`8aad1e03ebe361c876e13366d9ae24c0e015109442a5c68ab392049fa6e0e34c`.

Before official shutdown, `sync; mount -o remount,ro /` returns0 and the actual
mount table shows root ext2 ro. The emulator then closes normally. The separate
check process reboots from ROM and finds the same file/hash. ID0 is unchanged
and its attempted block write is rejected. TCR0x8000/MMU enabled, MC68060/75MHz,
12+128MiB are read after the real-root checks. All terminal and XEiJ processes
exit0 via socket/log close and official `prgTini`; no signal/kill is used.

A one-byte corrupted IPL payload is refused at the IPL checksum, with PC0x2170,
SR0x2700 and MMU disabled. Linux/root init does not run, and ID1 remains byte
for byte unchanged. After all normal/GUI/bad cases have closed, readonly
`e2fsck -fn` completes all5passes/exit0 with no inconsistencies. This verifies
normal sync/RO shutdown and independent-process persistence, not sudden-power-
loss durability.

Power request to the actual shell prompt took107.65 and107.72seconds in the
headless runs and107.25seconds in the separate GUI run (each one observation,
75MHz target, host monotonic wall time, 100ms agent polling). These are not
emulated-cycle timings and are not directly compared with the noMMU builds.

- [Headless two-process conditions and hashes](validation.json)
- [Write UART](../../logs/disk-root/write-serial.log) /
  [state and normal cleanup](../../logs/disk-root/write-emulator.log)
- [Independent check UART](../../logs/disk-root/check-serial.log) /
  [state and normal cleanup](../../logs/disk-root/check-emulator.log)
- [Actual short-lived serial GUI image](../images/disk-root-serial.png) /
  [GUI result](validation-gui.json)
- [Corrupt-payload result](validation-bad.json) /
  [actual rejection bytes](../../logs/disk-root/bad-serial.log)
- [Post-close fsck](../../logs/disk-root/fsck.log)
- [Preserved final artifact hashes](artifacts-final.json)
- [Verified boot media layout](boot-layout.json) /
  [actual zero-initrd linked ELF](actual-zero-initrd-layout.json)
- [Legacy initrd-present layout](legacy-layout.json) /
  [byte-invariance proof](legacy-stage2-regression.json)
- [Precise initial partial-input observation, cause unestablished](legacy-initial-observation.json)
  / [linked-input mismatch guard](linked-input-guards.json)
- [36 real builder rejection cases in temporary project copies](build-guards.json)

Mount/remount changes filesystem metadata and therefore ID1's whole-image hash.
Each run's JSON identifies its state; artifacts-final.json identifies the final
preserved disk after the GUI and bad-boot checks. The user data proof hash is
invariant. Initial prototype/unbooted images are retained separately and are not
presented as successful boot media.
