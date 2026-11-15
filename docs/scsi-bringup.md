# Internal SCSI PIO bring-up (#27)

The internal controller is the Fujitsu MB89352 at `0xe96020`, odd byte
registers at stride two. `CONFIG_X68000_SCSI` connects it to the Linux SCSI and
sd layers. The host uses initiator ID 7, asynchronous PIO, one command at a time,
LUN 0 only, no DMA and no disconnect/reselection. A blocking queuecommand
callback is serialized by a mutex; polling has a five-second command deadline.
Hardware SCSI IRQs remain disabled. This does not use Human68k SCSI ROM calls
after the kernel handover.

## Read-only policy and limits

All targets, including ID 0, are read-only in this first implementation. An
explicit inquiry/read/status/medium-lock allowlist reaches the bus; data-out and
other commands return DATA PROTECT. MODE SENSE responses reflect this enforced
policy so sd marks the block device read-only too. CHECK CONDITION is followed
by REQUEST SENSE before completion. Commands are limited to 4 KiB of data.

Controller errors reset the controller and assert SCSI RST before recovery;
absent targets use bounded selection timeout. Hardware reset recovery, IRQs,
DMA, reselection, nonzero LUNs and writes/filesystem persistence are not validated
by the normal-read tests. In particular, block-layer write rejection is not an
independent raw SG_IO write-opcode test.

## 68000 compiler workarounds

Debian m68k GCC 14.2.0-19 generated odd-address WORD/LONG accesses from explicit
builtin copies even with `-m68000`, strict alignment and `-fno-store-merging`.
Three observed faults were:

1. INQUIRY CDB memset followed by byte replacements: `CLR.L` at FP-83.
2. `put_unaligned_be16` for MODE SENSE(10): `MOVE.W` at FP-53.
3. kernfs symlink construction's `memcpy(s, "../", 4)`: a constant LONG store
   to a destination ending in an odd byte offset.

Only `CONFIG_X68000` uses these BSP workarounds:

- Disable the m68k header's explicit builtin memcpy/memset/memcmp macros and
  call the existing alignment-aware architecture routines instead.
- In `include/vdso/unaligned.h`, copy the 2/4/8-byte native values with explicit
  volatile byte accesses. Helper argument/value types and sizes stay unchanged.

The original behavior remains in the non-X68000 preprocessor branch. There is
no final SCSI-core source edit: a temporary CDB-only memset workaround was
removed after fixing the architecture path. The cost of using out-of-line
architecture copies has not been benchmarked here.

[Actual fault frames](scsi-evidence/68000-faults.json), disassemblies at the
faulting PCs and compiler outputs are in [scsi-evidence](scsi-evidence/).
[The reproducer](../tests/toolchain/unaligned-copy.c) covers builtin copies,
byte-copy replacements and calls to the architecture routines. Its flags and
the real kernel SCSI compile command are stored alongside the outputs.

## Isolated emulator test

Worktree/container/volume: `scsi-driver` / `pro68k-scsi-driver`.
Serial TCP port: 54372. ID 0 is an independent generated Human68k boot disk;
ID 1 is a newly created deterministic 8 MiB disk. No user HDD is partitioned
or modified. `tests/xeij/make-scsi-read-fixture.py` refuses to replace an existing
file. Every data sector carries its full 32-bit LBA and inverse, so high-LBA
aliasing is detectable. Sector zero instead has the X68SCSI1 initialization
header required by XEiJ. It is visible disk data, not a hidden host prefix.

`tests/xeij/scsi-read-test.py` checks capacities and read-only state through
Linux, reads ID 0 sector zero and six ID 1 sectors through `/dev/sd*` and BusyBox
`dd`, compares every byte with the host fixture, rejects a write attempt and
checks that both backing-image hashes remain unchanged. The final route uses
SCSI ID 0 / Human68k / LOADLIN.X, with FD/HFS disconnected and no debugger RAM
injection. `serial-capture.py` saves actual TCP bytes without opening another GUI.

Screenshots come from XEiJ's real framebuffer. Close only the owned emulator
through `BootAgent`'s `quit` command (`XEiJ.prgTini()` on the EDT). The headless
capture handles socket EOF or its own `quit` command and closes its log/socket.
Never kill Java processes by name.

## Validation status

The final generated ID 0 HDD boot passed on MC68000 / 24 MHz / 12 MiB. Linux
recognized distinct capacities for ID 0 (16448 sectors) and ID 1 (16384 sectors).
All seven sector comparisons passed, including ID 1's final LBA 16383. The
block write failed with `Read-only file system`; both disk hashes remained
unchanged through official emulator shutdown. XEiJ and the headless capture
exited with status zero after `prgTini` closed media and serial resources.

Both SCSI-enabled and SCSI-disabled kernel builds passed without warnings.
Applying the patch to fresh Linux source reproduced all nine modified original
files byte for byte. Compiler evidence includes all three observed faults.

See [validation](scsi-validation.json), [read results](scsi-read-test.json),
[media hashes](scsi-media-manifest.json), [fixture](scsi-fixture-manifest.json),
[raw serial log](../logs/2026-11-16-scsi-readonly-boot.log) and
[emulator shutdown log](../logs/2026-11-16-scsi-readonly-emulator.log).

![Actual XEiJ framebuffer: two disks and final sector](images/scsi-linux-readonly.png)

The cache-page warnings are expected: this XEiJ target does not implement the
queried MODE SENSE page. The midlayer falls back to its default cache policy.
This test establishes read-only block I/O, not ext2/ext4 persistence.

## Primary references

- Local XEiJ `xeij/SPC.java`: register map, SCMD/phase transitions and HDS format.
- https://github.com/NetBSD/src/blob/trunk/sys/dev/ic/mb89352.c
- https://github.com/NetBSD/src/blob/trunk/sys/dev/ic/mb89352reg.h
- Linux 7.3.4 `include/scsi/scsi_host.h`, `drivers/scsi/` and m68k string routines.

NetBSD supplies the selection-timeout values for the 5 MHz x68k controller and
reference FIFO/phase ordering. This is a small independent Linux PIO host,
not NetBSD's complete interrupt/reselection implementation.
