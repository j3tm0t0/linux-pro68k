# Timer tick cost on a plain 68000 (#44)

## Symptom

The real Compact XVI booted at 24 MHz but stopped at 16 MHz, at a different
point on each run and without the fatal `!` marker. (The first report had the
clock labels swapped; `logs/2026-11-xvi-44/README.md` maps each log to the
clock verified later with a Human68k loop timing.)

XEiJ reproduces it at 12 MHz and below. The CPU keeps running: PC sampling
shows it inside the MFP timer C interrupt (IPL 6) almost all the time. The
interrupt takes longer than its 10 ms period while a task runs, so the next
interrupt is pending as soon as it returns and nothing else makes progress.
The old diagnostic kernel on the real machine at 16 MHz was still printing
new lines 20 minutes after power-on (`w16-1`).

## Measurement

`PRO68K_DIAG=1 scripts/build-kernel.sh` adds the counters. Timer C counts
200 -> 1 at 20 kHz, so its counter gives the elapsed time since interrupt
entry in 50 us steps, modulo one 10 ms period. A timer C request still
pending on exit is counted too; it means the next period started before the
handler returned, which a late start can also cause. Stamps inside `legacy_timer_tick` and
`update_process_times` split the cost. The counters are read from XEiJ memory with the BootAgent `dump`
command (addresses from `System.map`).

With a shell busy loop running (`while :; do :; done`), HZ=100, XEiJ:

| Clock | Timer interrupt | `update_wall_time` | `sched_tick` |
| --- | --- | --- | --- |
| 24 MHz | 3.7 ms | 1.0 ms | 1.9 ms |
| 16 MHz | 5.6 ms | 1.5 ms | 2.9 ms |
| 12 MHz | over 7.6 ms, with overruns | | |

XEiJ does not model the slower expansion RAM ($200000-$BFFFFF on this XVI,
1.7-1.9x slower than the 2 MiB main RAM in a Human68k loop test), where the
kernel's data and stacks live, so the real machine is slower than these
figures.

About half of the samples were in 64-bit multiply/divide helpers. The 68000
has only 16x16 multiply and 32/16 divide; Linux's generic helpers work one
bit at a time.

## Changes

- `kernel/x68k-math.c`: `mul_u32_u32` (four `mulu.w`), `__muldi3`, and
  `__div64_32` (`divu.w` per 16-bit digit for divisors up to 16 bits, a
  32-step register loop otherwise). The diagnostic build runs a self-test of
  3000 pseudo-random cases plus 32 fixed divisor-boundary cases against bit-serial references at boot. Gain: about 10%
  (3.7 -> 3.35 ms at 24 MHz).
- HZ=50. Timer C cannot run below 78 Hz (4 MHz / 200 / 256), so the
  interrupt stays at 100 Hz and `tick()` calls `legacy_timer_tick` on every
  second interrupt. The `mfp-c` clocksource still counts every interrupt.
  Scheduler and sleep granularity become 20 ms.

## Results

XEiJ, debugger RAM load, HZ=50: the shell prompt appears at 24, 16, 12 and
10 MHz, with and without `PRO68K_DIAG`.

Real XVI, SCSI ID 0 via LOADLIN.X, diagnostic HZ=50 image
(`a1b4c3b4...07f8`): prompt at 16 MHz twice and at 24 MHz once; the
arithmetic self-test reported 0 errors each time. Logs: `h16-1`, `h16-2`,
`h24-1` in `logs/2026-11-xvi-44/`.

## Open

- The real-machine `.ts` files time-stamp each line when its newline
  arrives. The prompt line ends only when `random: crng init done` is
  printed, so its time stamp is not the prompt's. Counting the one-per-second
  heartbeat dots, the prompt appeared 6-8 s after `pro68k: starting` (h16-1,
  h16-2, h24-1).
- The idle odd-numbered interrupts still go through `do_IRQ`; returning from
  the assembly entry would remove that cost.
- In the HZ=50 diagnostic build, `timer irq avg` covers every interrupt,
  including the odd ones that return at once; `kernel tick avg` covers only
  the interrupts that call `legacy_timer_tick`.
- What makes `update_wall_time` cost about 1 ms at 24 MHz is not yet broken
  down further.
