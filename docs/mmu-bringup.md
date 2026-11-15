# Motorola MMU Linux bring-up

Issue #39 adds a separate normal `CONFIG_MMU=y` Linux 7.3.4 path. It does not
replace the MC68000/noMMU/bFLT configuration. The requested target is XEiJ
060turbo, MC68060 at 75 MHz, base RAM 12 MiB and local RAM 128 MiB. The RAM is
not a contiguous 140 MiB: the two bootinfo chunks are `0x00000000..0x00bfffff`
and `0x10000000..0x17ffffff`.

## Measured result

The dedicated 060turbo instance reported MPU=9 (MC68060), 75.0 MHz and on-chip
FPU=6. After the standard Motorola-MMU Linux head.S ran, its actual state was
`mmuTCR=32768` (`0x8000`), `mmuEnabled=true`, SRP=`0x1000`; URP changes with
process context. Linux reported 143360 KiB total RAM (140 MiB) and both chunks.

The embedded `/init` is a libc-free, ordinary static m68k ELF executable, not
bFLT. It executes as PID1, forks, and the child deliberately reads unmapped
virtual address `0x40000000`. The parent waits for the child, confirms SIGSEGV
11, prints the following result and waits in pause():

```
MMU ELF init: PID1 entry (normal ELF, no bFLT)
MMU ELF init: fork + child SIGSEGV isolation PASS
```

This tests real user address-space fault isolation, rather than merely setting
a config flag. It is not yet a BusyBox or Debian shell. A separate Debian Ports
rootfs task is preparing that userland.

- [Validation and artifact SHA-256](mmu-060-validation.json)
- [Unmodified captured serial bytes](../logs/2026-11-16-mmu-060-140m.log)
- [Emulator CPU/MMU state](../logs/2026-11-16-mmu-060-state.log)
- [Actual serial terminal screenshot](images/mmu-060-serial.png)

The serial banner's first part is missing when SCC initialization resets the
emulator's output queue. It has not been reconstructed. The source version,
config and binary hashes are recorded separately.

The log also says `This architecture does not have kernel memory protection.`
That message is about `CONFIG_ARCH_HAS_STRICT_KERNEL_RWX` in `init/main.c`, not
absence of the MMU or absence of user address-space isolation. The enabled MMU
state and the isolated SIGSEGV test above are independent evidence.

## Implementation

- `scripts/mmu/patch-kernel.py` patches a virgin Linux 7.3.4 tree, independently
  from the existing 68000 BSP patch.
- A local, non-upstream-assigned machine ID 15 selects `config_BSP`.
- The upstream Motorola-MMU head.S constructs the page tables and enables the
  MMU. The local addition maps the X68K I/O range uncached at its identity
  address; it does not bypass standard RAM/user mappings with transparent
  translation.
- The BSP configures SCC-A 78125 8N1 and the MFP-C 100 Hz timer. It uses generic
  m68k interrupt frames and the user-vector API; there is no 68000 six-byte
  frame normalization here.
- The test bootstrap initializes SCC-A and exception capture, then jumps to the
  kernel loaded at physical `0x1000`. Standard Linux/m68k big-endian bootinfo
  records are appended at `_end`: machine, CPU, FPU, MMU, two memory chunks and
  command line. CPU and MMU tags are `CPU_68060`/`MMU_68060` (8), FPU tag is
  `FPU_68060` (8), matching the explicitly selected emulator configuration.

The first 12 MiB-only run reached kernel MMU/timer initialization but panicked
because the test bootinfo incorrectly said there was no FPU. The emulator had
its 060 FPU enabled. Supplying the correct FPU tag fixed that metadata error;
no kernel FPU requirement was bypassed. The failed run is preserved in
[its original log](../logs/2026-11-16-mmu-060-missing-fpu-tag.log).

## Reproduction

Use a dedicated Linux Docker volume/container, never the running noMMU or SCSI
bring-up environment. The development instance uses `pro68k-mmu-68030` and port
54373. Its volume started with an unmodified Linux archive, not the noMMU tree.
Container tools are those in the project's Dockerfile. Inside the container:

```sh
/project/scripts/mmu/build-stubs.sh
/project/scripts/mmu/build-kernel.sh
```

For a different rootfs, pass `MMU_INITRAMFS=/project/path/to/newc-list-or-root`
and `MMU_ARTIFACT_PREFIX=mmu-debian`; these outputs stay separate from the small
ELF test. Do not label a newly built rootfs as booted until it actually runs.

Launch an independent emulator and connect the headless serial capture before
booting. Keep only the necessary emulator instance; close finished GUI tools:

```sh
XEIJ_HOME=/path/to/xeij PRO68K_SERIAL_PORT=54373 scripts/run-xeij.sh \
  -model=060turbo -mpu=6 -clock=75 -localmemory=128 > build/xeij-mmu.log 2>&1
# In another terminal (no extra GUI window):
python3 tests/xeij/mmu/serial-capture.py --port 54373
# With that serial capture active:
python3 tests/xeij/mmu/test-boot.py --emulator-log build/xeij-mmu.log
```

This route intentionally uses debugger RAM loading. Human68k/LOADLIN.X media
handover, Linux screen/keyboard drivers and persistent storage on this MMU
configuration have not been implemented or validated.

## Why the 030 setting is not a 68030 MMU result

The installed XEiJ 0.26.10.08 source calls its 030 execution core MC68EC030.
`MC68EC030.irpPgen()` explicitly skips the PMMU extension word as a dummy for
030 checks. `PMOVE` of a disabled TC value (`0x00c00000`) followed by a readback
left the output sentinel unchanged at `0x5a5a5a5a` in an actual 25 MHz EC030 run
(MPU=4). [Raw four-byte result](mmu-probe030-tc.bin). It is not a supported
68030 PMMU test. The first stub did not preserve a complete serial message
(only its last byte was captured), so the serial byte alone is not the proof;
the saved four-byte RAM readback and execution state are. The real 68060
translation code is in `MC68060.java`.

Primary source references are the local XEiJ sources `MC68EC030.java`,
`MC68060.java`, `Model.java`, `Settings.java`, and the unmodified Linux 7.3.4
`arch/m68k/kernel/head.S`, `arch/m68k/mm/motorola.c`, and `init/main.c`.
