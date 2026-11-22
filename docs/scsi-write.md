# Opt-in SCSI ID 1 writes (#49)

> #79 以降: 書き込める ID は `PRO68K_SCSI_WRITE_ID=1〜6` (既定 4、`0` で無効) で選ぶ。`PRO68K_SCSI_WRITE_ID1` は廃止。現在の構成は `docs/data-disk.md`。以下は #49 時点の記録。

The MC68000/noMMU MB89352 PIO host can write a disposable target at SCSI ID 1.
Every target remains read-only by default. Add `x68k_scsi_write_id=1` to the
kernel command line to enable ID 1 only; other values keep writes disabled.
ID 0 is always protected, including raw `/dev/sg0` SG_IO requests. No existing
user HDD or the earlier read-only validation fixture was modified.

`scripts/docker-exec.sh env PRO68K_SCSI_WRITE_ID1=1 /project/scripts/build-kernel.sh` is the optional test build setting. The
container environment argument is required because docker-exec does not forward
arbitrary host environment variables. The ordinary build omits the opt-in.

## Command and error policy

WRITE(6), WRITE(10) and SYNCHRONIZE CACHE(10) are the only added commands. Writes
require DMA_TO_DEVICE, an exact 512-byte-sector CDB/data length match and at
most eight sectors (4 KiB). FUA/DPO/protection/group/link/control flags are not
implemented and are rejected. Data is copied from the Linux scatterlist to the
owned bounce buffer before selection; DATA OUT is transferred through the FIFO.
The data phase must match the expected direction, and a short DATA OUT fails.
The original target's MODE SENSE write-protect bit is preserved; the host adds
write protection for every target except explicitly enabled ID 1.

Disallowed target/operation returns DATA PROTECT / 27h. Malformed permitted
commands return ILLEGAL REQUEST / 24h before bus selection. FORMAT, MODE SELECT,
WRITE SAME, UNMAP, WRITE(12/16), and SYNCHRONIZE CACHE(16) remain unsupported.
All command phases share a five-second emulated-jiffies deadline; absent targets
have a bounded selection timeout. Transport errors assert SCSI reset with a
500-us hold and 250-ms recovery wait. A partially completed write is not atomic.
Target CHECK CONDITION triggers REQUEST SENSE; its actual returned length is
passed in `scsi_cmnd.sense_len`. Host-generated rejection sense uses fixed
format and is checked through raw SG_IO. XEiJ supplies a legacy four-byte
SCSI-1 invalid-command response; Linux cannot normalize it and collects sense
again through EH, leaving zero sense bytes in the final raw response. The
suite therefore asserts target CHECK CONDITION and subsequent recovery, not a
specific sense key for this legacy target error. SCSI-1 sense conversion is a
known limitation, not implemented here.

The suite checks target-generated error/sense and a subsequent successful read.
A stuck controller and reset recovery have not been fault-injected; finite wait
code and recovery policy are present, but normal reads/writes do not prove that
fault path. There is no DMA, IRQ, disconnect/reselection or filesystem support
added by this change. Emulator persistence is not a claim about physical media.

## Reproduce in an isolated worktree

Use the existing userland build flow and matching `-msep-data` toolchain. Copy its
base initramfs to `artifacts/rootfs-base.cpio`, then run inside the dedicated
container:

```sh
scripts/docker-exec.sh /project/scripts/build-scsi-write-test.sh
scripts/docker-exec.sh env PRO68K_SCSI_WRITE_ID1=1 /project/scripts/build-kernel.sh
```

Create new dedicated ID 0 and ID 1 images only while no emulator uses them.
`make-scsi-read-fixture.py` creates an unused deterministic 8-MiB image; rename
the new output to `scsi-write-id1.hds` and retain an identical private copy as
`scsi-write-original.hds`. Never repurpose another worktree's fixture. ID 0 is
built with `make-media.py --hdd-only` and a private Human68k template.

```sh
XEIJ_HOME=/path/to/xeij PRO68K_SERIAL_PORT=54378 \
  python3 tests/xeij/scsi-write-test.py
```

The runner starts two separate XEiJ processes sequentially. Each boots ID 0 /
Human68k / LOADLIN.X with FD and HFS disconnected; no debugger RAM injection is
used. The first writes known patterns at LBA 17, 1021–1028, 16383, 41, and 57–64
(19 sectors). It exercises ordinary block writes, raw WRITE(6), 4-KiB WRITE(10),
and SYNCHRONIZE CACHE. Both processes test raw protection/direction/length/flag
rejections, target CHECK CONDITION and a successful read after errors.

The first process exits through official EDT `XEiJ.prgTini()` and closes the
backing files/socket. The second opens the same media anew and compares every
pattern byte. The host independently compares all disk sectors against the
unused original, proving exactly those 19 sectors changed and ID 0 did not.
There is no signal/kill fallback on exit timeout. Real serial bytes and the real
XEiJ framebuffer are saved. Keep the raw persistence disks for future reference;
create separate disks for ext2 work.

## Bring-up findings

The initial byte expression `((unsigned)cdb[7] << 8) | cdb[8]` was folded into an
odd-address MOVE.W by GCC 14.2.0 despite the 68000 build flags. The saved frame
and code are in [scsi-write-evidence](scsi-write-evidence/). The implementation
uses `get_unaligned_be16`, whose CONFIG_X68000 byte-copy workaround already
exists. There is no new global compiler or unaligned-helper change here.

Raw SG_IO also exposed missing `sense_len` propagation in the earlier host.
Saving bytes in `sense_buffer` alone was insufficient for the Linux 7.3.4 sg
completion path; this change records the actual length as well.

## Validation

The final two-process media boot passed: all 19 sectors matched after restart,
exactly those sectors differed from the unused original, ID 0 SHA256 stayed
unchanged, and no disk bytes changed during the second read/rejection process.
Both XEiJ processes and both headless captures exited zero through official
cleanup. The screenshot was inspected from the real framebuffer.

See [validation and hashes](scsi-write-validation.json),
[boot-media manifest](scsi-write-media.json),
[write serial](../logs/2026-11-16-scsi-write-serial.log),
[restart serial](../logs/2026-11-16-scsi-check-serial.log),
[write emulator/cleanup](../logs/2026-11-16-scsi-write-emulator.log),
[restart emulator/cleanup](../logs/2026-11-16-scsi-check-emulator.log), and
[actual build output](../logs/2026-11-16-scsi-write-build.log).

![Actual XEiJ persistence and protection results](images/scsi-write-persist.png)

Build and helper compile passed without warnings. Build inputs/hashes are
in [scsi-write-build.json](scsi-write-build.json). The base BusyBox initramfs and
matching toolchain were copied from previous validated work; this is not another
claim of a clean userland build.

For #29: BusyBox has `mount` and `umount` enabled; `sync` and `mkfs.ext2` are
currently disabled. The mount/umount/sync availability was checked from the
running BusyBox applet list in both processes. Enable `sync` and the kernel's
ext2 filesystem separately.
XEiJ detects the sector size from its X68SCSI1 sector-zero signature, which this
raw test preserves. Account for that visible boot-area data when creating a
whole-disk filesystem.
