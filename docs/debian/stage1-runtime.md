# Debian Ports m68k stage1 execution on XEiJ

Issue #43 integrates the authenticated package payload prepared by [PR #47](https://github.com/j3tm0t0/linux-pro68k-private/pull/47), head `fc259db6b7eac5503f648ccf8b45a40a1f1be878`, with the normal MMU kernel from #46. This is a **Debian Ports unstable package-payload stage1**, not a configured Debian minbase installation. Package maintainer scripts have not run.

## Actual result

XEiJ 060turbo, MC68060 / 75 MHz, base 12 MiB plus local 128 MiB booted Linux 7.3.4 with `CONFIG_MMU=y`. The compressed initrd was unpacked by Linux and its `/init` script was interpreted by genuine Debian dash as PID1.

The real serial stream contains:

```text
DEBIAN_STAGE1_DASH_START pid=1
ld.so (Debian GLIBC 2.43-7) stable release version 2.43.
DEBIAN_STAGE1_LOADER_EXIT=0
DEBIAN_DASH_EXEC_OK
DEBIAN_DASH_CHILD_OK
DEBIAN_DASH_WAIT_OK
DEBIAN_STAGE1_EXEC_EXIT=0
DEBIAN_STAGE1_INTERACTIVE
```

The loader resolved Debian `libc.so.6` and `/lib/ld.so.1`. After the prompt appeared, commands were sent through the real emulated SCC-A receive path:

- dash arithmetic `6*7` returned `DEBIAN_RX_ARITH=42`;
- dash wrote a file under RAM-backed `/tmp`, read it back, and returned `DEBIAN_FILE=data`;
- the Debian mawk executable calculated `40+2` and returned `DEBIAN_MAWK=42`.

These responses are checked as complete output lines, rather than matching the echoed input text. A separate state read confirmed enabled MMU TCR `0x8000`, CPU=9/75.0 MHz/FPU=6, base RAM 12582912 bytes and mapped local RAM 134217728 bytes at `0x10000000`.

- [Runtime conditions and hashes](stage1-runtime.json)
- [Test result](stage1-test.txt)
- [Actual serial bytes](../../logs/debian/2026-11-16-stage1.log)
- [Actual CPU/MMU/RAM state](../../logs/debian/2026-11-16-stage1-state.log)
- [Actual temporary serial GUI screenshot](../images/debian-stage1-serial.png)

The shell reports that job control is off: it is PID1 on `/dev/console`, not a getty-created controlling terminal. This limitation does not invalidate the child/wait and UART tests. There is no persistent disk rootfs or MMU-version LOADLIN.X handover yet.

## Safe external initrd layout

A large rootfs embedded in the kernel could cross the old test bootstrap at `0x300000`. The adapter now checks the kernel image, `_end` plus a 4 KiB bootinfo budget, and stub length **before stopping the CPU or modifying guest memory**. Overlap is rejected.

Debian is loaded separately into local RAM at physical `0x14000000`. Its location and size are passed through the standard Linux/m68k `BI_RAMDISK` record. The adapter requires the selected 128 MiB local-RAM configuration and limits the archive to the remaining 64 MiB of that bank. `CONFIG_RD_GZIP=y` enables decompression. This avoids moving a large rootfs into the bootstrap reservation.

The tested kernel `_end` is `0x1ce000`, below `0x300000`; the Debian gzip newc archive is 4629964 bytes. Its SHA-256 is `e1b9dd2ca39bac02976bf6e2aac9722eba3bfea6bd3b9711e5ac90d7ea80cc8f`.

The overlap guard was tested against a live Debian guest with a deliberately invalid `_end`. The adapter refused the load, and the same guest then answered `DEBIAN_GUARD_ALIVE=42` through its serial shell. See [guard result](stage1-guard-test.txt), [rejection](../../logs/debian/2026-11-16-stage1-guard-rejection.log), and [guest response](../../logs/debian/2026-11-16-stage1-guard-alive.log).

The earlier ELF PID1/fork/SIGSEGV core test remains independent. Its known-good binary is preserved as `artifacts/linux-mmu-core.bin`, SHA-256 `00ff289ae8eb8055a22da77ddafb014ee4d5b1756d80919973cb2468dff7f6b1`; the Debian test does not replace that evidence.

## Reproduction

Prepare the signed Debian payload with PR #47, then copy its archive into the owned MMU worktree's `artifacts/`. Do not edit another task's rootfs or use its live container.

```sh
# Inside the independent MMU build container:
MMU_ARTIFACT_PREFIX=mmu-debian /project/scripts/mmu/build-kernel.sh
# Start one owned XEiJ as documented in ../mmu-bringup.md, then:
python3 tests/xeij/mmu/serial-capture.py --port 54373
# With that headless capture active:
python3 tests/xeij/mmu/debian-stage1-test.py --boot \
  --emulator-log build/xeij-debian.log
python3 tests/xeij/mmu/test-bootstrap-guard.py \
  --emulator-log build/xeij-debian.log
```

The startup adapter uses `linux-mmu-debian.bin`, `System-mmu-debian.map`, the existing `linux-stub.bin` and the copied `debian-stage1.cpio.gz`. This is debugger loading, not media boot.

## Graceful lifecycle

A selected owned XEiJ is shut down with its new `quit` agent command, which invokes official `XEiJ.prgTini()` on the EDT. Its log records CPU stop and the FDC/HDC/SPC/HFS/SCC cleanup calls, then socket and listening-port closure. In the tested run, both XEiJ and headless capture exited with code 0; no SIGINT, kill, pkill or killall was used. [Lifecycle log](../../logs/debian/2026-11-16-stage1-lifecycle.log).

`SerialConsole` now handles window closing or a `close` command by closing its own socket, allowing the log's try-with-resources to finish, and disposing its window. The actual screenshot was obtained during one short GUI session, followed by that close operation and exit code 0. Normal log capture remains headless. A headless capture also accepts `close` and closes its socket/log normally.
