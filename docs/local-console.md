# Local console bring-up

Tracked by #31 (hardware #32, fbcon #33, keyboard #34, integration #35).
PR #36 depends on the working serial/BusyBox implementation in PR #30.
Worktree: `.codex/worktrees/local-console/`.

## Display and mode selection

`kernel/x68k-video.c` exposes the first text-VRAM plane as a monochrome
fbdev device. Text VRAM starts at `0xe00000`: four 128 KiB planes, each with
1024 × 1024 storage and a 128-byte stride. Visible width does not change the
stride. The driver clears all planes, disables simultaneous-plane writes and
write masks, sets black/white palette entries, zeroes text scroll, and enables
only the text layer. Linux fbcon supplies scrolling, cursor and VT handling.

The 68000-specific `x68k-blit.S` transfers packed 1bpp rows directly into VRAM,
without reading and masking destination words. Word/long transfers are used only
when the source and row width are aligned; other cases use bytes. Text scroll
register R11 provides 1024-line wrapping. The fbcon legacy acceleration path is
enabled so ordinary scrolling changes the hardware origin instead of redrawing
every character. Aligned full-width four-line moves use CRTC raster copy;
unsupported rectangles retain the generic copy fallback.

The default is mode 19, VGA 640 × 480 (approximately 31.469 kHz / 59.94 Hz).
The driver also accepts `x68k_video=16` (768 × 512, 31.5 kHz) and
`x68k_video=18` (1024 × 848 interlace, approximately 24.699 kHz).
These are explicit CRTC presets, rather than assumptions about Human68k's mode.

Build a preset with:

```sh
scripts/docker-exec.sh env PRO68K_VIDEO_MODE=18 /project/scripts/build-kernel.sh
```

The mode is currently selected in the built-in kernel command line. LOADLINU.X
has no runtime command-line override yet. Each kernel/media image must be
rebuilt for its selected mode. `/init` mounts devtmpfs, procfs and sysfs, then executes BusyBox init.
The inittab starts independent interactive shells on tty1, tty2, tty3 and ttyX0.
Printk also continues on SCC-A ttyX0 at 78125 bps.

## Fonts

Three compiled-in bitmap fonts are selected with Opt.1 + keypad `+` / `-`:
VGA 8×8, VGA 8×16 (default), Terminus 16×32. Main-keyboard Shift+`;` (`+` on
X68000) and `-` also work with Opt.1. Endpoints stop rather than wrap.
One change occurs per press; hardware repeated make codes are consumed until
release. Font changes run in a workqueue under the console lock, outside the
keyboard interrupt. Screen timing stays fixed; fbcon resizes the VT and its
terminal dimensions when the font changes. Shortcut key make/break events are
consumed before they reach the Linux keyboard handler. Opt.1 is reserved as the
font modifier; Opt.2 maps to Alt.

Opt.1 + F1/F2/F3 selects tty1/tty2/tty3. The kernel allocates those VTs before
enabling keyboard IRQs; BusyBox init supplies one shell per terminal. Switching
uses the standard deferred VT callback. The chord is consumed, and each VT
retains its own text buffer, shell and font. Changing font on one VT does not
change the mode or the fonts of the other VTs.

| Mode | 8×8 | 8×16 | 16×32 |
|---|---|---|---|
| 640×480 | 80×60 | 80×30 | 40×15 |
| 768×512 | 96×64 | 96×32 | 48×16 |
| 1024×848 | 128×106 | 128×53 | 64×26 |

## Keyboard

`kernel/x68k-keyboard.c` registers a Linux input keyboard, fed by the MFP
USART receiver-full interrupt (vector 0x4c, logical IRQ 7). Bit 7 marks release.
Timer B supplies the USART clock: 4 MHz / 4 / 13 / 2 / 16, approximately 2404
baud. The serial-only BSP disabled Timer B, so receiver initialization alone
was insufficient; the driver explicitly restores its clock. Timer B's own
interrupt remains disabled. MFP timer C (system tick) and SCC-A are independent.

The rootfs uses a reduced BusyBox configuration (`configs/busybox.config`).
The previous 583 KiB executable needed a 1 MiB contiguous bFLT allocation;
several simultaneous shells could fail even with over 5 MiB free in total.
Reducing BusyBox to about 263 KiB lowers that allocation requirement. Tools
include hush, init, mount, uname, cat, ls, head, stty, seq, basic file utilities,
ps, free and dmesg. This is an intentional small bring-up userland.

Repeated hardware make codes are reported as Linux key-repeat events; Linux
software repeat is disabled to avoid a second independent repeat timer.

The first key map supports letters, digits, modifiers, navigation and keypad.
Punctuation currently follows Linux's default US VT map; full Japanese keymap,
kana composition and LED synchronization are follow-up work. This is an ASCII
bring-up console, not Japanese text rendering.

## Validation

Use an independent build container/volume (`pro68k-local-console`), emulator
configuration and disk copy, with TCP port 54370. Do not drive or write the
serial bring-up instance's state. `tests/xeij/keyboard-test.py` starts a kernel
via the debugger for driver iteration, then drives XEiJ keyboard make/break
APIs. Those APIs feed the emulated MFP; they do not inject Linux input events
or write screen pixels. The test types shell commands, checks a marker sent
from the local shell to ttyX0, changes fonts and saves actual emulator frames. It also checks terminal dimensions with `stty size`
and distinct shell variables after switching through all three VTs.
Media boot must be verified separately. `scripts/make-media.py --hdd-only`
can rebuild only the SCSI disk when iterating larger display kernels.

Screenshots and serial logs describe emulator behavior; real-hardware timing,
24 MHz display alignment, interlace flicker and high-speed serial reliability
remain separate checks.

## Register distinction

The supervisor-area register is `0xe86001`. `0xe8e001` controls contrast.
The original serial integration used the wrong address and blanked the display;
that has been corrected. Preserved Human68k text alone does not prove fbcon.

Primary implementation references:

- XEiJ `xeij/CRTC.java`: standard mode timing table and plane controls.
- XEiJ `xeij/VideoController.java`: palette and layer controls.
- XEiJ `xeij/Keyboard.java`, `xeij/MC68901.java`: scan codes and USART clock.
- https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/dev/grf_tv.c
- https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/dev/ite_tv.c
- https://github.com/NetBSD/src/blob/trunk/sys/arch/x68k/dev/kbd.c
- https://stdkmd.net/xeij/

## Recorded emulator results (2026-11-15)

1024×848: debugger RAM entry, keyboard commands, all three fonts and their
terminal dimensions, shortcut consumption, three independent VT shells and
font retention after switching all passed. See
[the test result](console-1024-test.txt) and
[raw serial output](../logs/2026-11-15-console-1024.log).

At 24 MHz, 200 lines from `seq 1 200` on the local 1024×848 VT using 8×16
font took 54.96 seconds before acceleration and 10.00 seconds afterwards,
about 5.5× faster. Each is a single host-wall-time measurement between guest
serial markers, sampled every 20 ms. BusyBox was also reduced between runs;
this is an end-to-end comparison, not an isolated assembly microbenchmark.
It is not a real-hardware measurement or a maximum frame-rate claim.

- [Before](console-scroll-baseline.json)
- [After](console-scroll-optimized.json)
- [Actual output after 200 lines](images/console-1024-scroll.png)
- [8×16 font](images/console-1024-8x16.png)
- [16×32 font](images/console-1024-16x32.png)
- [tty2](images/console-1024-tty2.png)
- [tty3](images/console-1024-tty3.png)

The first assembly prototype checked only source alignment. An odd destination
byte offset caused a 68000 address error during typing. The corrected loop
checks both addresses and the row length before choosing word/long transfers;
unaligned cases use byte transfers. The complete tests above ran after that fix.


640×480: SCSI ID 0 → Human68k → LOADLIN.X → `/init` → local and serial shells
passed with the same font/VT test. FDDs and host filesystem were disconnected;
no debugger RAM injection was used. See [test result](console-640-scsi-test.txt),
[raw serial output](../logs/2026-11-15-console-640-scsi.log),
[screen](images/console-640-scsi.png), and
[media hashes](console-media-manifest.json).

The new two-FD images were generated and passed filesystem checks, but this
console build was runtime-tested through SCSI only. Mode 16 (768×512) is an
implemented preset without a runtime test in this iteration. The older serial
build's FD and boot-time results remain recorded separately.
