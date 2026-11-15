# Emulator validation

Target: XEiJ 0.26.10.08, MC68000, MMU absent, 12 MiB, 24.0 MHz, 78125 bps.
No physical machine was driven. The Linux root filesystem is an initramfs;
Linux SCSI drivers and ext2/ext4 are not part of this bring-up.

## Boot paths

- Direct debugger RAM load: initial kernel entry to BusyBox prompt, about 25.3 s.
- Two 1,261,568-byte FDs: Human68k -> LOADLIN.X -> two image pieces -> Linux.
- 512-byte-sector SCSI ID 0: Human68k -> LOADLIN.X -> LINUX.BIN -> Linux.
  FDD and host filesystem are disconnected for this test.

Each recorded measurement JSON describes one run, the route and sampling.
Power-on timings are about 39.9 s for FD and 35.1 s for SCSI. These are XEiJ
measurements, not predictions for a real drive. Loader-message timings are
observed serial events, not cycle-exact function-entry breakpoints.

## Commands checked on booted media

`tests/xeij/smoke-test.py` sends one command at a time and checks its result:

- uname reports 7.3.4 and m68k.
- procfs can be mounted.
- cpuinfo reports MC68000, no MMU, no FPU.
- meminfo is readable; the tested run reports 9376 KiB managed by Linux,
  5680 KiB free and 5204 KiB available at the sampled point.
- A marker can be written into a RAM file and read back by an external applet.

The terminal paces each character at 150 ms and waits for the prompt. XEiJ's
single-byte receive model drops input under the shorter pacing tried during
bring-up. The 78125 bps clock setting and input pacing are separate conditions;
sustained high-rate receive operation has not been validated.

Clocking in cpuinfo is estimated from delay-loop calibration and reads 17.6 MHz;
XEiJ's actual mpuClockMHz field confirms 24.0 MHz for the timed runs.

## Other checks

- Cross-compiled Linux kernel and Human68k LOADLIN.X.
- Rebuilt libc, libgcc, CRT objects and BusyBox for one msep-data ABI.
- Applied patch-kernel.py to unmodified files extracted from Linux 7.3.4.
- Generated both media variants and ran rb-cli fsck on each.
- Ran Python compilation, shell syntax checks and git diff --check.

A full new-volume rebuild of the final end-to-end setup remains a separate
M1 reproducibility check. The active build reused the toolchain source/build
cache while rebuilding modified components.

## Evidence

Raw logs live in logs/, screenshots in docs/images/, timing and smoke receipts
in docs/. The first loader and kernel-banner bytes can be lost when XEiJ's SCC
queue is reset; recordings are preserved without synthesizing missing text.
The canonical mission narrative is the GitHub Wiki.
