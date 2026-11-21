// SPDX-License-Identifier: GPL-2.0
/* Minimal Sharp X68000 noMMU BSP: SCC-A console, MFP-C 100 Hz tick. */
#include <asm/irq_regs.h>
#include <linux/init.h>
#include <linux/console.h>
#include <linux/interrupt.h>
#include <linux/irq.h>
#include <linux/clocksource.h>
#include <linux/tty.h>
#include <linux/tty_driver.h>
#include <linux/tty_flip.h>
#include <linux/timer.h>
#include <linux/pm.h>
#include <linux/reboot.h>
#include <linux/delay.h>
#include <linux/workqueue.h>
#include <linux/syscalls.h>
#include <asm/machdep.h>
#include <asm/setup.h>
#include <asm/traps.h>
#include "ints.h"
void __init trap_init(void);
#define REG(a) (*(volatile unsigned char *)(a))
#define MFP(n) REG(0xe88001 + 2*(n))
#define SCC REG(0xe98005)
#define DATA REG(0xe98007)
static void delay_scc(void) { asm volatile("nop; nop; nop; nop; nop; nop; nop; nop" ::: "memory"); }
static void wr(unsigned char r, unsigned char v) { SCC=r; delay_scc(); SCC=v; delay_scc(); }
/* The status check and the data write must not be split by the diagnostic
 * heartbeat in the timer interrupt, or a byte is written to a full buffer. */
static void x68k_putc(unsigned char c)
{
 unsigned long flags;
 local_irq_save(flags);
 while (!(SCC & 4)) ;
 DATA=c; delay_scc();
 local_irq_restore(flags);
}
static void puts_serial(const char *s) { while (*s) { if (*s=='\n') x68k_putc('\r'); x68k_putc(*s++); } }
static struct tty_driver *driver;
static struct tty_port port;
static const struct tty_port_operations port_ops = { };
static void console_write(struct console *co, const char *s, unsigned int n)
{ while (n--) { if (*s=='\n') x68k_putc('\r'); x68k_putc(*s++); } }
static struct tty_driver *x68k_console_device(struct console *co, int *idx) { *idx=0; return driver; }
static struct console con = { .name="ttyX", .write=console_write, .device=x68k_console_device,
 .flags=CON_PRINTBUFFER, .index=-1 };
/* Called from x68k_fault_common with interrupts masked; polled serial only. */
static void puthex(u32 v, int digits)
{
 while (digits--) x68k_putc("0123456789abcdef"[(v>>(4*digits))&15]);
}
static void put_u32_be(const u16 *p) { puthex(((u32)p[0]<<16)|p[1], 8); }
void x68k_fault_report(unsigned long vec, const u16 *frame);
void x68k_fault_report(unsigned long vec, const u16 *frame)
{
 const u32 *regs=(const u32 *)0x804;
 int i;
 puts_serial("\nX68000 fatal exception: vector ");
 puthex(vec,2);
 puts_serial(vec==2 ? " bus error" : vec==3 ? " address error" : vec==4 ? " illegal instruction"
  : vec==5 ? " zero divide" : vec==15 ? " uninitialized interrupt" : vec==24 ? " spurious interrupt"
  : (vec>=25 && vec<=31) ? " autovector" : (vec>=32 && vec<=47) ? " trap" : "");
 if (!vec) {
  /* head.S's entry before trap_init(): the frame format is unknown. */
  puts_serial("(before trap_init) raw frame:");
  for (i=0; i<7; i++) { x68k_putc(' '); puthex(frame[i],4); }
  puts_serial("\n");
  return;
 }
 if (vec==2 || vec==3) {
  puts_serial(" fc/rw="); puthex(frame[0],4);
  puts_serial(" addr="); put_u32_be(frame+1);
  puts_serial(" ir="); puthex(frame[3],4);
  frame+=4;
 }
 puts_serial(" sr="); puthex(frame[0],4);
 puts_serial(" pc="); put_u32_be(frame+1);
 puts_serial("\n");
 for (i=0; i<15; i++) {
  puts_serial(i<8 ? " d" : " a"); x68k_putc('0'+(i&7)); x68k_putc('='); puthex(regs[i],8);
  if (i==7) puts_serial("\n");
 }
 /* Supervisor stack before the exception; USP is what A7 was in user mode. */
 puts_serial(" ssp="); puthex((u32)(frame+3),8);
 puts_serial(" usp="); puthex(*(const u32 *)0x840,8);
 puts_serial(frame[0]&0x2000 ? " (supervisor)\n" : " (user)\n");
}
static void halt(void) { local_irq_disable(); puts_serial("\nX68000 halted. Reset to restart.\n"); for (;;) asm volatile("stop #0x2700"); }
extern void system_call(void), x68k_timer_entry(void), x68k_scc_entry(void), x68k_kbd_entry(void), x68k_power_entry(void), x68k_spc_entry(void);
extern char x68k_fault_stubs[];
void __init trap_init(void)
{
 unsigned int i;
 for (i=2; i<256; i++) _ramvec[i] = (e_vector)(x68k_fault_stubs + 8*(i-2));
 _ramvec[32] = system_call;
 _ramvec[0x45] = x68k_timer_entry;
 _ramvec[0x70] = x68k_scc_entry;
 _ramvec[0x4c] = x68k_kbd_entry;
 _ramvec[0x42] = x68k_power_entry;
 _ramvec[0x6c] = x68k_spc_entry;
}
/* Logical IRQs: 5 timer C (IMRB bit 5), 6 SCC, 7 keyboard (IMRA bit 4), 8 power switch (IMRB bit 2),
 * 9 SPC (no mask here; see spc_interrupt). */
static void mask_irq(struct irq_data *d) { if (d->irq==9) return; if (d->irq==6) wr(1,0); else if (d->irq==7) MFP(9) &= ~0x10; else if (d->irq==8) MFP(10) &= ~0x04; else MFP(10) &= ~0x20; }
static void unmask_irq(struct irq_data *d) { if (d->irq==9) return; if (d->irq==6) wr(1,0x10); else if (d->irq==7) MFP(9) |= 0x10; else if (d->irq==8) MFP(10) |= 0x04; else MFP(10) |= 0x20; }
static struct irq_chip chip={ .name="X68K-MFP", .irq_mask=mask_irq, .irq_unmask=unmask_irq };
void __init init_IRQ(void)
{
 irq_set_chip_and_handler(5, &chip, handle_simple_irq);
 irq_set_chip_and_handler(6, &chip, handle_simple_irq);
 irq_set_chip_and_handler(7, &chip, handle_simple_irq);
 irq_set_chip_and_handler(8, &chip, handle_simple_irq);
 irq_set_chip_and_handler(9, &chip, handle_simple_irq);
}
static u32 ticks;
static u64 read_clock(struct clocksource *cs) { return ticks; }
static struct clocksource clock={ .name="mfp-c", .rating=100, .read=read_clock,
 .mask=CLOCKSOURCE_MASK(32), .flags=CLOCK_SOURCE_IS_CONTINUOUS };
#ifdef CONFIG_X68000_DIAG
static u8 diag_tick_start;
/* Timer C counts down; elapsed 50 us counts since irq entry, modulo one tick. */
static u32 diag_since(u8 start) { return ((int)start-(int)MFP(17)+200)%200; }
static u32 diag_hard_sum, diag_hard_n;
/* Cumulative 50 us counts from timer irq entry to each stage of the tick:
 * 0 wall time, 1 account+timers, 2 rcu+irq_work, 3 before sched_tick, 4 after sched_tick,
 * 5 before update_wall_time. */
static u32 diag_stage[6];
void x68k_diag_stamp(int n) { diag_stage[n]+=diag_since(diag_tick_start); }
#endif
static irqreturn_t tick(int irq, void *unused)
{
 ++ticks;
#if HZ == 50
 /* Timer C cannot count below 78 Hz; run the kernel tick every second interrupt. */
 if (ticks & 1) return IRQ_HANDLED;
#endif
 legacy_timer_tick(1);
#ifdef CONFIG_X68000_DIAG
 /* Time spent in the timer tick itself, before irq_exit runs softirqs. */
 diag_hard_sum+=diag_since(diag_tick_start); ++diag_hard_n;
 /* One raw byte per second, independent of printk and the console lock. */
 if (!(ticks%100)) { while (!(SCC & 4)) ; DATA='.'; delay_scc(); }
#endif
 return IRQ_HANDLED;
}
#ifdef CONFIG_X68000_DIAG
/* Real-hardware diagnostics (#44): interrupt counts and MFP state at boot
 * milestones, plus a tick-rate check against the display's vertical period. */
static u32 diag_irqs[4]; /* logical IRQs 5-8 */
#define DIAG_COUNT(n) do { if ((n)-5 < ARRAY_SIZE(diag_irqs)) ++diag_irqs[(n)-5]; } while (0)
static u32 diag_tick_sum, diag_tick_max, diag_tick_n, diag_tick_pending;
void x68k_diag(const char *where)
{
 u32 n=READ_ONCE(diag_tick_n), h=READ_ONCE(diag_hard_n);
 /* Times are modulo the 10 ms timer C period. */
 pr_info("x68k-diag %s: timer irq avg=%uus max=%uus (mod 10ms) pending-at-exit=%u of %u; kernel tick avg=%uus of %u\n", where,
  n ? READ_ONCE(diag_tick_sum)/n*50 : 0, READ_ONCE(diag_tick_max)*50,
  READ_ONCE(diag_tick_pending), n, h ? READ_ONCE(diag_hard_sum)/h*50 : 0, h);
 pr_info("x68k-diag %s: ticks=%u irq5=%u irq6=%u irq7=%u irq8=%u IERA=%02x IERB=%02x IPRA=%02x IPRB=%02x ISRA=%02x ISRB=%02x IMRA=%02x IMRB=%02x VR=%02x TCDCR=%02x\n",
  where, ticks, diag_irqs[0], diag_irqs[1], diag_irqs[2], diag_irqs[3], MFP(3), MFP(4), MFP(5), MFP(6),
  MFP(7), MFP(8), MFP(9), MFP(10), MFP(11), MFP(14));
}
/* GPIP bit 4 is V-DISP. Count timer ticks and polling iterations across 64
 * vertical periods: the first is independent of CPU speed, the second is
 * independent of the timer. Each wait is bounded. */
void x68k_diag_rate(void)
{
 u32 t0=READ_ONCE(ticks), loops=0, limit; int frames;
 for (frames=0; frames<64; ++frames) {
  for (limit=2000000; (MFP(0)&0x10) && --limit; ++loops) ;
  if (!limit) break;
  for (limit=2000000; !(MFP(0)&0x10) && --limit; ++loops) ;
  if (!limit) break;
 }
 pr_info("x68k-diag rate: %d vertical periods, %u ticks, %u polls\n", frames, READ_ONCE(ticks)-t0, loops);
}
#else
#define DIAG_COUNT(n) do { } while (0)
#endif
#ifdef CONFIG_X68000_DIAG
/* Timer C counts 200 -> 1 at 20 kHz, so one count is 50 us of the 10 ms tick.
 * A timer C request still pending on exit means the next period has started
 * before the handler returned: a long handler, or one that began late. */
static void diag_tick_end(u8 start)
{
 u32 t=diag_since(start);
 diag_tick_sum+=t; ++diag_tick_n;
 if (t>diag_tick_max) diag_tick_max=t;
 if (MFP(6)&0x20) ++diag_tick_pending;
}
#endif
void process_int(int vec, struct pt_regs *regs)
{
 int irq = vec==0x70 ? 6 : vec==0x4c ? 7 : vec==0x42 ? 8 : vec==0x6c ? 9 : 5;
#ifdef CONFIG_X68000_DIAG
 u8 start=MFP(17);
 diag_tick_start=start;
#endif
 DIAG_COUNT(irq);
 do_IRQ(irq, regs);
#ifdef CONFIG_X68000_DIAG
 if (irq==5) diag_tick_end(start);
#endif
}
static void __init timer_init(void)
{
 if (request_irq(5, tick, IRQF_TIMER, "mfp-c", NULL)) panic("MFP timer IRQ");
 /* 4 MHz / 200 / 200 = 100 Hz. Automatic end-of-interrupt mode. */
 MFP(11)=0x40; MFP(14)=0; MFP(17)=200;
 MFP(4)=0x20; MFP(10)=0x20; MFP(14)=0x70;
 clocksource_register_hz(&clock, 100);
}
/* reboot (#90): restart from the IPL ROM like a reset. The ROM's own entry
 * ($FF0010) sets SR=$2700, loads SSP and executes RESET, which resets the
 * peripherals, then boots Human68k again from the SRAM boot device. */
static void x68k_reset(void)
{
 local_irq_disable();
 puts_serial("\nX68000: restarting from the IPL ROM\n");
 while (!(SCC & 4)) ;
 /* Let the last byte leave the shift register: two 10-bit frames. */
 mdelay(DIV_ROUND_UP(20000, CONFIG_X68000_BAUD) + 1);
 asm volatile("movew #0x2700,%%sr\n\t"
  "moveal 0xff0000,%%sp\n\t"
  "moveal 0xff0004,%%a0\n\t"
  "jmp %%a0@" : : : "memory");
 for (;;) ;
}
void __init config_BSP(char *command, int len)
{
 unsigned int i;
 MFP(3)=0; MFP(4)=0; MFP(9)=0; MFP(10)=0;
 MFP(12)=0; MFP(13)=0; MFP(14)=0;
 REG(0xe9c001)=0; /* IOC interrupt mask */
 for (i=0; i<4; ++i) REG(0xe84007+0x40*i)=0x10; /* abort DMA */
 REG(0xe86001)=0; /* supervisor-area register: lowest 8 KiB only */
 wr(9,0xc0); wr(4,0x44); wr(1,0); wr(3,0xc0); wr(5,0x60);
 wr(10,0); wr(11,0x50); wr(12,((5000000U+16U*CONFIG_X68000_BAUD)/(32U*CONFIG_X68000_BAUD))-2); wr(13,0); wr(14,3);
 wr(3,0xc1); wr(5,0xea); wr(9,0);
 mach_sched_init=timer_init; mach_reset=x68k_reset; mach_halt=halt;
 register_console(&con);
 pr_info("X68000: MC68000, no MMU, 12 MiB RAM, SCC-A %d 8N1\n", CONFIG_X68000_BAUD);
}
/* Front power switch. GPIP bit 2 reads 0 while the switch is on; turning it
 * off raises the line and, with AER bit 2 set, requests MFP channel 2. The
 * machine stays powered while the switch, the RTC alarm or EXPWON is low, or
 * until $00, $0F, $0F are written to the system port at $E8E00F. */
#define SYSPORT_POWER REG(0xe8e00f)
static void x68k_power_off(void)
{
 local_irq_disable();
 /* Send the message first: with the switch already off, power drops at once. */
 puts_serial("\nX68000: power-off requested. If the machine is still on, turn off the front power switch.\n");
 while (!(SCC & 4)) ;
 /* Let the last byte leave the shift register: two 10-bit frames. */
 mdelay(DIV_ROUND_UP(20000, CONFIG_X68000_BAUD) + 1);
 SYSPORT_POWER=0x00; SYSPORT_POWER=0x0f; SYSPORT_POWER=0x0f;
 for (;;) asm volatile("stop #0x2700");
}
/* orderly_poweroff() runs /sbin/poweroff, which signals PID 1. Before BusyBox
 * init is ready that signal can be lost, so if the machine is still running
 * 30 s later, sync from this worker (waiting for completion) and power off. */
static void power_fallback(struct work_struct *w)
{
 pr_emerg("X68000: shutdown did not finish, syncing and powering off\n");
 ksys_sync();
 pr_emerg("X68000: sync done\n");
 kernel_power_off();
}
static DECLARE_DELAYED_WORK(power_fallback_work, power_fallback);
static void power_request(void)
{
 pr_emerg("X68000: front power switch turned off, shutting down\n");
 orderly_poweroff(true);
 schedule_delayed_work(&power_fallback_work, 30*HZ);
}
static irqreturn_t power_switch(int irq, void *unused)
{
 if (!(MFP(0)&0x04)) return IRQ_HANDLED; /* switch back on: ignore */
 disable_irq_nosync(8); /* one request is enough */
 power_request();
 return IRQ_HANDLED;
}
static int __init power_switch_init(void)
{
 int ret;
 pm_power_off=x68k_power_off;
 MFP(1) |= 0x04; /* AER: request on the rising edge (switch turned off) */
 MFP(6) = ~0x04; /* clear a stale channel 2 request */
 ret=request_irq(8,power_switch,0,"power-switch",NULL);
 if (ret) return ret;
 MFP(4) |= 0x04; /* IERB */
 pr_info("X68000 front power switch: %s, shutdown on switch-off\n", (MFP(0)&0x04) ? "off" : "on");
 /* Act only on a switch-off edge. The switch already reads off when the
  * machine was powered by the RTC alarm or EXPWON/REMOTE; shutting down on
  * that level would make such a boot impossible. */
 return 0;
}
device_initcall(power_switch_init);
/* Internal SPC interrupt (#88). The SCSI driver polls INTS and does not
 * enable SPC interrupts, but the real XVI still delivers vector 0x6c. Keep
 * the asserted INTS bits for the driver (x68k-scsi.c reads and clears them
 * together with the register) and acknowledge them so the request drops. */
#define SPC_INTS REG(0xe96029)
u8 x68k_spc_ints;
/* Set by x68k-scsi.c while a command runs at IPL 1. irq_exit() can still
 * run softirqs with IPL 0, which lets this handler in mid-command. */
int x68k_spc_busy;
static irqreturn_t spc_interrupt(int irq, void *unused)
{
 static unsigned int empty;
 u8 v;
 if (x68k_spc_busy) {
  /* Leave INTS to the polled state machine; resume the interrupted code
   * with level 1 masked until it next enables interrupts. */
  get_irq_regs()->sr |= 0x0100;
  return IRQ_HANDLED;
 }
 v=SPC_INTS;
 if (v) { x68k_spc_ints|=v; SPC_INTS=v; empty=0; return IRQ_HANDLED; }
 /* A request that INTS does not explain cannot be acknowledged here and
  * would re-enter forever at level 1. Stop with the SPC state instead. */
 if (++empty>=1000) {
  local_irq_disable();
  puts_serial("\nX68000: SPC interrupt with INTS=0 repeated; halting. SCTL=");
  puthex(REG(0xe96023),2); puts_serial(" PSNS="); puthex(REG(0xe9602b),2);
  puts_serial(" SSTS="); puthex(REG(0xe9602d),2); puts_serial(" SERR="); puthex(REG(0xe9602f),2);
  puts_serial("\n");
  for (;;) asm volatile("stop #0x2700");
 }
 return IRQ_HANDLED;
}
static int __init spc_interrupt_init(void)
{
 return request_irq(9,spc_interrupt,0,"spc",NULL);
}
arch_initcall(spc_interrupt_init);
static int tty_open(struct tty_struct *tty, struct file *f) { return tty_port_open(&port,tty,f); }
static void tty_close(struct tty_struct *tty, struct file *f) { tty_port_close(&port,tty,f); }
static ssize_t tty_write(struct tty_struct *tty, const u8 *s, size_t n)
{ size_t i; for(i=0;i<n;++i) x68k_putc(s[i]); return n; }
static unsigned int write_room(struct tty_struct *tty) { return 256; }
static unsigned int chars_in_buffer(struct tty_struct *tty) { return 0; }
static void x68k_tty_hangup(struct tty_struct *tty) { tty_port_hangup(&port); }
static const struct tty_operations ops={ .open=tty_open,.close=tty_close,.write=tty_write,
 .write_room=write_room,.chars_in_buffer=chars_in_buffer,.hangup=x68k_tty_hangup };
static irqreturn_t serial_rx(int irq, void *unused)
{
 int n=64;
 while ((SCC&1) && n--) { unsigned char c=DATA; delay_scc(); tty_insert_flip_char(&port,c,TTY_NORMAL); }
 tty_flip_buffer_push(&port);
 SCC=0x38; delay_scc(); /* reset highest interrupt under service */
 return IRQ_HANDLED;
}
static int __init serial_init(void)
{
 int ret;
 tty_port_init(&port);
 port.ops=&port_ops;
 driver=tty_alloc_driver(1,TTY_DRIVER_REAL_RAW);
 if (IS_ERR(driver)) return PTR_ERR(driver);
 driver->driver_name="x68k-scc"; driver->name="ttyX";
 driver->major=204; driver->minor_start=240; driver->type=TTY_DRIVER_TYPE_SERIAL;
 driver->subtype=SERIAL_TYPE_NORMAL; driver->init_termios=tty_std_termios;
 driver->init_termios.c_cflag=BOTHER|CS8|CREAD|CLOCAL;
 driver->init_termios.c_ispeed=CONFIG_X68000_BAUD;
 driver->init_termios.c_ospeed=CONFIG_X68000_BAUD;
 tty_set_operations(driver,&ops); tty_port_link_device(&port,driver,0);
 ret=tty_register_driver(driver); if(ret) return ret;
 ret=request_irq(6,serial_rx,0,"scc-a",NULL); if(ret) return ret;
 wr(2,0x70); wr(9,8); wr(1,0x10);
 pr_info("X68000 SCC-A ttyX0 ready (interrupt RX)\n"); return 0;
}
device_initcall(serial_init);
