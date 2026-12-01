// SPDX-License-Identifier: GPL-2.0
/* Minimal Sharp X680x0 Motorola-MMU BSP: SCC-A console, MFP-C 100 Hz tick. */
#include <linux/init.h>
#include <linux/console.h>
#include <linux/interrupt.h>
#include <linux/irq.h>
#include <asm/irq_regs.h>
#include <linux/clocksource.h>
#include <linux/tty.h>
#include <linux/tty_driver.h>
#include <linux/tty_flip.h>
#include <linux/timer.h>
#include <asm/machdep.h>
#include <asm/setup.h>
#include <asm/traps.h>
#include <asm/irq.h>

#define REG(a) (*(volatile unsigned char *)(a))
#define MFP(n) REG(0xe88001 + 2*(n))
#define SCC REG(0xe98005)
#define DATA REG(0xe98007)
static void delay_scc(void) { asm volatile("nop; nop; nop; nop; nop; nop; nop; nop" ::: "memory"); }
static void wr(unsigned char r, unsigned char v) { SCC=r; delay_scc(); SCC=v; delay_scc(); }
static void x68k_putc(unsigned char c) { while (!(SCC & 4)) cpu_relax(); DATA=c; delay_scc(); }
static void puts_serial(const char *s) { while (*s) { if (*s=='\n') x68k_putc('\r'); x68k_putc(*s++); } }
static struct tty_driver *driver;
static struct tty_port port;
static const struct tty_port_operations port_ops = { };
static void console_write(struct console *co, const char *s, unsigned int n)
{ while (n--) { if (*s=='\n') x68k_putc('\r'); x68k_putc(*s++); } }
static struct tty_driver *x68k_console_device(struct console *co, int *idx) { *idx=0; return driver; }
static struct console con = { .name="ttyX", .write=console_write, .device=x68k_console_device,
 .flags=CON_PRINTBUFFER, .index=-1 };
static void halt(void) { local_irq_disable(); puts_serial("\nX680x0 MMU test halted. Reset to restart.\n"); for (;;) asm volatile("stop #0x2700"); }
#define TIMER_IRQ (IRQ_USER+5)
#define SERIAL_IRQ (IRQ_USER+0x30)
/* Vector 0x6c: internal MB89352 SPC, level 1. */
#define SPC_IRQ (IRQ_USER+0x2c)
/* The SPC has no mask in this BSP: the driver never enables its interrupts,
 * so the request is acknowledged at INTS in spc_interrupt(). */
static void mask_irq(struct irq_data *d) { if (d->irq==SERIAL_IRQ) wr(1,0); else if (d->irq!=SPC_IRQ) MFP(10)&=~0x20; }
static void unmask_irq(struct irq_data *d) { if (d->irq==SERIAL_IRQ) wr(1,0x10); else if (d->irq!=SPC_IRQ) MFP(10)|=0x20; }
static unsigned int start_irq(struct irq_data *d) { m68k_irq_startup(d); unmask_irq(d); return 0; }
static void stop_irq(struct irq_data *d) { mask_irq(d); m68k_irq_shutdown(d); }
static struct irq_chip chip={ .name="X68K-MMU", .irq_startup=start_irq, .irq_shutdown=stop_irq,
 .irq_mask=mask_irq, .irq_unmask=unmask_irq };
static void __init x68k_irq_init(void)
{
 m68k_setup_user_interrupt(0x40,64);
 irq_set_chip_and_handler(TIMER_IRQ,&chip,handle_simple_irq);
 irq_set_chip_and_handler(SERIAL_IRQ,&chip,handle_simple_irq);
 irq_set_chip_and_handler(SPC_IRQ,&chip,handle_simple_irq);
}
/* Internal SPC interrupt, as in the 68000 BSP (kernel/x68k.c). The SCSI
 * driver polls INTS and does not enable SPC interrupts, but real hardware
 * (the XVI, and the X68030 at "unexpected interrupt from" vector 0x6c) still
 * delivers it. Keep the asserted INTS bits for x68k-scsi.c and acknowledge
 * them so the request drops. */
#define SPC_INTS (*(volatile u8 *)0xe96029)
u8 x68k_spc_ints;
/* Set by x68k-scsi.c while a command runs at IPL 1. */
int x68k_spc_busy;
static irqreturn_t spc_interrupt(int irq, void *unused)
{
 static unsigned int empty;
 u8 v;
 if (x68k_spc_busy) {
  /* Leave INTS to the polled state machine; resume with level 1 masked. */
  get_irq_regs()->sr |= 0x0100;
  return IRQ_HANDLED;
 }
 v=SPC_INTS;
 if (v) { x68k_spc_ints|=v; SPC_INTS=v; empty=0; return IRQ_HANDLED; }
 if (++empty>=1000) {
  local_irq_disable();
  puts_serial("\nX680x0: SPC interrupt with INTS=0 repeated; halting.\n");
  for (;;) asm volatile("stop #0x2700");
 }
 return IRQ_HANDLED;
}
static int __init spc_interrupt_init(void)
{
 return request_irq(SPC_IRQ,spc_interrupt,0,"spc",NULL);
}
arch_initcall(spc_interrupt_init);
static u32 ticks;
static u64 read_clock(struct clocksource *cs) { return ticks; }
static struct clocksource clock={ .name="mfp-c", .rating=100, .read=read_clock,
 .mask=CLOCKSOURCE_MASK(32), .flags=CLOCK_SOURCE_IS_CONTINUOUS };
static irqreturn_t tick(int irq, void *unused) { ++ticks; legacy_timer_tick(1); return IRQ_HANDLED; }

static void __init timer_init(void)
{
 if (request_irq(TIMER_IRQ, tick, IRQF_TIMER, "mfp-c", NULL)) panic("MFP timer IRQ");
 /* 4 MHz / 200 / 200 = 100 Hz. Automatic end-of-interrupt mode. */
 MFP(11)=0x40; MFP(14)=0; MFP(17)=200;
 MFP(4)=0x20; MFP(10)=0x20; MFP(14)=0x70;
 clocksource_register_hz(&clock, 100);
}
static void get_model(char *str) { strcpy(str,"Sharp X680x0 MMU bring-up"); }
void __init config_BSP(char *command, int len)
{
 unsigned int i;
 MFP(3)=0; MFP(4)=0; MFP(9)=0; MFP(10)=0;
 MFP(12)=0; MFP(13)=0; MFP(14)=0;
 REG(0xe9c001)=0; /* IOC interrupt mask */
 for (i=0; i<4; ++i) REG(0xe84007+0x40*i)=0x10; /* abort DMA */
 REG(0xe86001)=0; /* supervisor-area register: lowest 8 KiB only */
 wr(9,0xc0); wr(4,0x44); wr(1,0); wr(3,0xc0); wr(5,0x60);
 wr(10,0); wr(11,0x50); wr(12,((5000000U+16U*78125)/(32U*78125))-2); wr(13,0); wr(14,3);
 wr(3,0xc1); wr(5,0xea); wr(9,0);
 mach_sched_init=timer_init; mach_init_IRQ=x68k_irq_init; mach_get_model=get_model; mach_reset=halt; mach_halt=halt;
 register_console(&con);
 pr_info("X680x0 MMU BSP: kernel MMU enabled, SCC-A %d 8N1\n", 78125);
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
 driver->init_termios.c_ispeed=78125;
 driver->init_termios.c_ospeed=78125;
 tty_set_operations(driver,&ops); tty_port_link_device(&port,driver,0);
 ret=tty_register_driver(driver); if(ret) return ret;
 ret=request_irq(SERIAL_IRQ,serial_rx,0,"scc-a",NULL); if(ret) return ret;
 wr(2,0x70); wr(9,8); wr(1,0x10);
 pr_info("X68000 SCC-A ttyX0 ready (interrupt RX)\n"); return 0;
}
device_initcall(serial_init);
