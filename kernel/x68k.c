// SPDX-License-Identifier: GPL-2.0
/* Minimal Sharp X68000 noMMU BSP: SCC-A console, MFP-C 100 Hz tick. */
#include <linux/init.h>
#include <linux/console.h>
#include <linux/interrupt.h>
#include <linux/irq.h>
#include <linux/clocksource.h>
#include <linux/tty.h>
#include <linux/tty_driver.h>
#include <linux/tty_flip.h>
#include <linux/timer.h>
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
static void halt(void) { local_irq_disable(); puts_serial("\nX68000 halted. Reset to restart.\n"); for (;;) asm volatile("stop #0x2700"); }
extern void system_call(void), x68k_timer_entry(void), x68k_scc_entry(void), x68k_kbd_entry(void), x68k_fault_entry(void);
void __init trap_init(void)
{
 unsigned int i;
 for (i=2; i<256; i++) _ramvec[i] = (e_vector)x68k_fault_entry;
 _ramvec[32] = system_call;
 _ramvec[0x45] = x68k_timer_entry;
 _ramvec[0x70] = x68k_scc_entry;
 _ramvec[0x4c] = x68k_kbd_entry;
}
static void mask_irq(struct irq_data *d) { if (d->irq==6) wr(1,0); else if (d->irq==7) MFP(9) &= ~0x10; else MFP(10) &= ~0x20; }
static void unmask_irq(struct irq_data *d) { if (d->irq==6) wr(1,0x10); else if (d->irq==7) MFP(9) |= 0x10; else MFP(10) |= 0x20; }
static struct irq_chip chip={ .name="X68K-MFP", .irq_mask=mask_irq, .irq_unmask=unmask_irq };
void __init init_IRQ(void)
{
 irq_set_chip_and_handler(5, &chip, handle_simple_irq);
 irq_set_chip_and_handler(6, &chip, handle_simple_irq);
 irq_set_chip_and_handler(7, &chip, handle_simple_irq);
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
static u32 diag_irqs[3];
#define DIAG_COUNT(n) (++diag_irqs[(n)-5])
static u32 diag_tick_sum, diag_tick_max, diag_tick_n, diag_tick_pending;
void x68k_diag(const char *where)
{
 u32 n=READ_ONCE(diag_tick_n), h=READ_ONCE(diag_hard_n);
 /* Times are modulo the 10 ms timer C period. */
 pr_info("x68k-diag %s: timer irq avg=%uus max=%uus (mod 10ms) pending-at-exit=%u of %u; kernel tick avg=%uus of %u\n", where,
  n ? READ_ONCE(diag_tick_sum)/n*50 : 0, READ_ONCE(diag_tick_max)*50,
  READ_ONCE(diag_tick_pending), n, h ? READ_ONCE(diag_hard_sum)/h*50 : 0, h);
 pr_info("x68k-diag %s: ticks=%u irq5=%u irq6=%u irq7=%u IERA=%02x IERB=%02x IPRA=%02x IPRB=%02x ISRA=%02x ISRB=%02x IMRA=%02x IMRB=%02x VR=%02x TCDCR=%02x\n",
  where, ticks, diag_irqs[0], diag_irqs[1], diag_irqs[2], MFP(3), MFP(4), MFP(5), MFP(6),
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
 int irq = vec==0x70 ? 6 : vec==0x4c ? 7 : 5;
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
 mach_sched_init=timer_init; mach_reset=halt; mach_halt=halt;
 register_console(&con);
 pr_info("X68000: MC68000, no MMU, 12 MiB RAM, SCC-A %d 8N1\n", CONFIG_X68000_BAUD);
}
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
