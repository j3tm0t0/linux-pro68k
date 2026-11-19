# LOADLINU.X failure reporting and retry

`LOADLINU.X` (named `LOADLIN.X` before #84) is the Human68k loader for the fixed MC68000/noMMU configuration.
It reports failures on the X68000 screen and SCC-A (78125 bps, 8N1, no flow
control), then returns exit status 1 to Human68k. Every reported failure is
before IRQ masking, low-RAM stub installation and the jump to Linux.

| Code | Meaning | Retry |
| --- | --- | --- |
| E_ARGS | No filename, more than two names, or a name over 127 bytes | Use one raw image, or the two parts in order |
| E_MEMORY | The 7 MiB contiguous DOS allocation failed | Remove resident programs or reset into the minimal 12 MiB boot environment |
| E_OPEN | Human68k could not open the named part | Check filename, drive letter and inserted media; a missing B: part is not silently skipped |
| E_READ | Human68k returned a negative read result | Check the media, replace a damaged copy and retry; the raw DOS result is printed in hexadecimal |
| E_EMPTY | One of the named parts is empty | Regenerate/copy the complete image parts |
| E_SIZE | Combined image reaches the 7 MiB allocation limit | Use a combined image smaller than 7 MiB |
| E_IMAGE | Fewer than 64 bytes, or entry bytes are not `46 fc` | Use this project's raw `linux.bin`, not ELF `vmlinux` or a gzip archive |

The image check is a minimal entry/length check, not a whole-image checksum.
Compare the artifact SHA-256 with its build manifest before copying to media.
A corrupt byte elsewhere in a raw kernel is not guaranteed to be detected by
this loader. The separate standalone IPL has a payload checksum.

## RAM layout

The supported target remains 12 MiB, no MMU and no FPU. Human68k first allocates
7 MiB for staging. The loader accepts at most 7 MiB minus one byte of combined
input. After every file and entry check passes, it masks IRQs and copies a
small handover stub to `0x8000`. That stub performs an overlap-safe byte copy
to `0x100000`, switches the stack to `0xf0000` and jumps to the kernel. This
loader does not load the separate 68060/MMU kernel or external initrd.

## Retry from Human68k

1. Read the error code and named file from the screen or the serial capture.
2. At the Human68k prompt, fix the media/filename or free memory. A failed
   two-part load discards the staging allocation; retry both parts from the
   beginning rather than treating a failed second part as a successful boot.
3. Run `LOADLINU LINUX.BIN` from the SCSI boot drive, or
   `LOADLINU A:LINUX.001 B:LINUX.002` with both floppies inserted.
4. If Human68k has stopped responding, use the machine's reset operation (or
   XEiJ's reset operation) and boot the known Human68k system media again.
   This reset is for the emulated/guest machine; do not terminate Java with
   killall, name-based pkill, SIGINT or a forced kill.

A Human68k critical-device-error prompt may appear before a DOS read/open
returns to the loader. Follow that prompt to cancel the failing operation; the
loader can report the DOS error only after Human68k returns it. A missing file
on a present floppy and an actual unreadable sector are different cases.

## Validation

[Machine-readable record and hashes](boot-errors-validation.json).

The validation below used the loader under its old name, LOADLIN.X.
XEiJ MC68000/24MHz/12MiB ran an AUTOEXEC sequence of no arguments, missing
file, empty part, invalid entry, extra argument and a missing second part on
a present B: floppy. Each failure returned to DOS and the next LOADLIN ran;
the actual screen ends with `DOS RETURNED AFTER ALL ERRORS` and an A: prompt.
The repeated 7MiB allocations also succeeded after earlier error paths freed
the staging buffer. A separate SCSI image with an exactly 7MiB input reached
E_SIZE and returned to DOS. A 4MiB negative machine reached E_MEMORY. None of
these captures contains the Linux handover marker.

A normal SCSI-only boot, with FD/HFS disconnected and no debugger RAM load,
reached Linux and ran `uname -a; echo LOADER_RECOVERY_OK`. The new loader also booted from both 1.2MB FD images with SCSI/HFS disconnected
and ran the same shell marker. These are separate trials, not a literal reset
of the earlier DOS instance. Every owned emulator
was stopped using official prgTini, closed its controllers/socket, and exited 0.

- [FD error sequence, unmodified serial bytes](../logs/2026-11-16-loader-negative-fd.log)
- [Capacity rejection](../logs/2026-11-16-loader-negative-big.log)
- [Low-memory rejection](../logs/2026-11-16-loader-negative-memory.log)
- [Normal SCSI boot](../logs/2026-11-16-loader-positive-scsi.log)
- [Normal FD2 boot](../logs/2026-11-16-loader-positive-fd2.log)
- [Actual Linux console after FD2 boot](images/loader-positive-fd2.png)
- [Actual error screen and DOS prompt](images/loader-negative-fd.png)
- [Actual memory error screen](images/loader-negative-memory.png)
- [Actual Linux console after normal SCSI boot](images/loader-positive-scsi.png)

SCC reset between repeated invocations can discard a banner prefix from XEiJ's
output queue. Logs preserve missing prefixes and stray partial output without
reconstruction. The first capacity-test fixture mistakenly named unavailable
HFS drive C: and returned E_OPEN, not E_SIZE. Its [original capture](../logs/2026-11-16-loader-initial-fixture.log)
is retained; capacity was then tested using a separate SCSI media copy.

The actual negative-read return/physical damaged-sector case and overlong
filename rejection were not independently exercised. E_READ reports the
negative DOS result if returned; Human68k may first show its own critical-error
prompt. Hardware and physical media errors are not inferred from emulator
file-not-found tests.
