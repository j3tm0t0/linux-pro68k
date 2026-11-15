# 68060 MMU Linux from a standalone SCSI IPL

Issue #50 adds a media handover for the normal CONFIG_MMU=y Linux kernel. It is
separate from the MC68000/noMMU standalone path and the earlier debugger RAM
load used for MMU bring-up. The payload is genuine Debian Ports stage1, not a
configured minbase installation or a persistent Debian root filesystem.

## Layout

The ROM loads the existing 68000-compatible standalone IPL at physical 0x2000.
The IPL reads a checksummed payload from SCSI0 LBA64 into 0x100000 and jumps
there. That payload starts with a **68060-only** stage2 and contains the normal
Linux binary and the gzip initrd. No firmware services are called by stage2.

Stage2 flushes/disables CPU caches, copies its own code and bootinfo template to
0xb00000, then uses an explicit absolute jump to that copy. It uses a stack at
0xbf0000, disables translation/transparent translation, and sets VBR=0.
It first copies the initrd into 060turbo local RAM at physical 0x14000000,
then copies the kernel down to 0x1000. Forward copying is safe for the overlapping
kernel source/destination because the destination is lower. Kernel BSS is
zeroed through the linked `_end`; bootinfo immediately follows it.

The standard m68k bootinfo records identify local machine ID15 (not an upstream
assignment), CPU/FPU/MMU=68060, low RAM [0,12MiB), local RAM
[0x10000000,0x18000000), the initrd location/length and the serial command line.
Normal Linux head.S initializes its page tables and enables the MMU.

The build rejects an unaligned/oversized `_end`, an image exceeding `_end`,
an empty or oversized initrd, and a combined payload reaching the stage2
relocation area. The existing IPL verifies disk capacity, 512-byte sector
geometry, payload size/count and checksum before entering stage2.

This stage2 requires the specified MC68060/75MHz, base12MiB/local128MiB target;
it does not probe arbitrary hardware or claim 68030 support. Do not boot this
image on the noMMU baseline machine.

## Reproduction

Use an owned worktree/container/volume. Copy the authenticated gzip rootfs and
known Linux/MMU kernel plus matching System.map into its `artifacts/` directory.
The tested kernel comes from the independent MMU build, SHA256 recorded in the
manifest; this media integration reuses that binary rather than claiming a new
clean kernel build. Debian authentication and package limitations are recorded
in [the stage1 preparation](../debian/README.md).

```sh
# build/env.sh selects this worktree's dedicated container
scripts/docker-exec.sh /project/scripts/mmu/build-media.sh
XEIJ_HOME=/path/to/xeij python3 tests/xeij/mmu/test-media.py
XEIJ_HOME=/path/to/xeij python3 tests/xeij/mmu/test-media.py --bad
python3 tests/xeij/mmu/test-media-build.py
# Optional short real serial GUI capture, run sequentially:
XEIJ_HOME=/path/to/xeij python3 tests/xeij/mmu/test-media.py --gui
```

The output disk is exclusively created, not installed over an existing disk.
The test starts one XEiJ with explicit SCSI0 and no FD/HFS, CPU060/75MHz,
12+128MiB, and TCP54376 by default. Agent operations are limited to power,
read-only state and official quit; it does not inject RAM or set guest registers.
The serial terminal uses the actual SCC-A TCP stream. Both terminal and XEiJ
are closed normally and their exit codes checked; there is no kill fallback.

## Initial failure

The first stage2 used `jmp relocated`, which the assembler optimized into a
PC-relative jump. It remained in the source copy while the downward kernel
copy overwrote that code. Only the IPL checksum message appeared, and the CPU
returned into ROM exception code with MMU disabled. Replacing it with an
immediate absolute address in A0 followed by `jmp (A0)` fixed the handover.
The failure stream and state are preserved rather than reconstructed.

## Verified results

The real ROM/SCSI stream reaches the stage2 handover message, Linux initrd
unpacking, Debian glibc 2.43-7, dash PID1, child/fork/wait and the interactive
prompt. UART input produces complete response lines `MMU_MEDIA_ARITH=42` and
`MMU_MEDIA_MAWK=42`. Read-only state reports TCR=0x8000, MMU enabled, actual
CPU9/FPU6 at75MHz, and 12MiB low plus128MiB local RAM. Linux reports143360KiB.

- [Headless boot measurements and conditions](boot.json)
- [Headless real UART bytes](../../logs/mmu-media/boot.log)
- [Actual emulator state and graceful lifecycle](../../logs/mmu-media/boot-emulator.log)
- [Real short-lived serial GUI screenshot](../images/mmu-media-serial.png)
- [GUI run](gui.json) / [actual UART bytes](../../logs/mmu-media/gui.log)
- [Media/input hashes and layout](media-manifest.json)
- [Corrupt-payload rejection](bad.json) / [real stream](../../logs/mmu-media/bad.log)
- [Initial failure stream](../../logs/mmu-media/initial-relative-jump-serial.log)
  / [failure state and cleanup](../../logs/mmu-media/initial-relative-jump-state.log)

A one-byte payload corruption is rejected by the IPL checksum before stage2;
no Debian marker appears. The CPU is stopped at PC0x2170/SR0x2700 with the MMU
disabled. This tests payload corruption, not every possible SCSI/media error.
The IPL's initial banner and Linux banner are partly missing around SCC
reinitialization. Logs preserve those exact bytes without invented prefixes.

Measurements use host wall time from a power request to an actual serial `# `
prompt, with100ms command polling; they are not guest CPU cycle measurements.
Headless and GUI runs are recorded separately, with one sample each. They are
not an assembly-only speedup comparison with the noMMU target.

This is a serial-only Linux MMU BSP. Linux does not yet initialize the requested
VGA console or provide keyboard/VT support in this configuration; firmware
retains its display mode. The observed retained firmware display is768×512, with column230044 ticks,
138 total columns and timer1e12Hz (about31.5kHz horizontal).
The serial GUI screenshot is an actual live TCP
terminal, not Linux framebuffer output. PID1 has no job control, package
maintainer scripts remain unexecuted, and there is no persistent rootfs.
This emulator result is not a claim of physical X68060 success.

[Actual builder rejection tests](build-guards.json) also exercise an overlapping
bootinfo layout, empty initrd and an existing output file. Inputs are restored
and the disk SHA256 is checked unchanged after each attempted build.

The latest saved headless run reached the prompt in24.459 seconds; the separate
GUI run took24.141 seconds (each one sample, host wall time, same75MHz target).
