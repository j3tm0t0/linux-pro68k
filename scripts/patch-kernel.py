#!/usr/bin/env python3
"""Apply the local BSP to a fresh Linux 7.3.4 source tree (fail on drift)."""
import pathlib, sys, shutil
root=pathlib.Path(sys.argv[1]); project=pathlib.Path(__file__).resolve().parents[1]
def replace(file, old, new):
 p=root/file; s=p.read_text(); assert old in s, (file,old); p.write_text(s.replace(old,new,1))
replace('arch/m68k/Kconfig.machine','if M68KCLASSIC\n','if M68KCLASSIC\n\nconfig X68000\n\tbool "Sharp X68000 noMMU bring-up"\n\tdepends on !MMU\n\tselect FB\n\tselect FB_CFB_FILLRECT\n\tselect FB_CFB_COPYAREA\n\tselect FB_CFB_IMAGEBLIT\n\tselect FB_IOMEM_FOPS\n\nconfig X68000_SCSI\n\tbool "Internal MB89352 PIO SCSI (read-only by default)"\n\tdepends on X68000 && SCSI\n\nconfig X68000_BAUD\n\tint "SCC-A boot baud rate"\n\tdepends on X68000\n\tdefault 78125\n\trange 1200 78125\n\nconfig X68000_DIAG\n\tbool "X68000 boot diagnostics on the serial console"\n\tdepends on X68000\n\n')
replace('arch/m68k/68000/Makefile','obj-y\t\t\t+= entry.o ints.o timers.o m68328.o','obj-y += entry.o\nifeq ($(CONFIG_X68000),y)\nobj-y += x68k.o x68k-entry.o x68k-video.o x68k-keyboard.o x68k-blit.o x68k-math.o\nobj-$(CONFIG_X68000_SCSI) += x68k-scsi.o\nelse\nobj-y += ints.o timers.o m68328.o\nendif')
for f in ['x68k.c','x68k-entry.S','x68k-video.c','x68k-keyboard.c','x68k-blit.S','x68k-scsi.c','x68k-math.c']: shutil.copy(project/'kernel'/f,root/'arch/m68k/68000'/f)
# Normalize the 68000 six-byte hardware frame to Linux's eight-byte frame.
# These macros run only on X68000, not on DragonBall (68000 ISA, 68010-style frame).
p=root/'arch/m68k/include/asm/entry.h'; s=p.read_text()
start=s.index('#else /* !CONFIG_COLDFIRE */'); before=s[:start]; s=s[start:]
normal='''#ifdef CONFIG_X68000
 subql #2,%sp
 movew %sp@(2),%sp@
 movel %sp@(4),%sp@(2)
 clrw %sp@(6)
#endif
'''
for macro in ['SAVE_ALL_INT','SAVE_ALL_SYS']:
 s=s.replace('.macro '+macro+'\n','.macro '+macro+'\n'+normal,1)
s=s.replace('\trte\n','''#ifdef CONFIG_X68000
 movel %sp@(2),%sp@(4)
 movew %sp@,%sp@(2)
 addql #2,%sp
#endif
\trte
''',1)
p.write_text(before+s)
# GCC store merging can generate odd-address word accesses on a plain 68000.
replace('arch/m68k/Makefile','KBUILD_CFLAGS += -pipe -ffreestanding','KBUILD_CFLAGS += -pipe -ffreestanding\nifeq ($(CONFIG_X68000),y)\nKBUILD_CFLAGS += -fno-store-merging\nendif')

# 68000 64-bit multiply/divide helpers live in x68k-math.c (#44): the generic
# bit-serial versions made the timer tick exceed its 10 ms period at 16 MHz.
replace('arch/m68k/Kconfig','\tselect GENERIC_LIB_MULDI3\n','\tselect GENERIC_LIB_MULDI3 if !X68000\n')
replace('arch/m68k/include/asm/div64.h','#ifdef CONFIG_CPU_HAS_NO_MULDIV64\n#include <asm-generic/div64.h>','#ifdef CONFIG_CPU_HAS_NO_MULDIV64\n#ifdef CONFIG_X68000\n#include <linux/types.h>\nu64 x68k_mul_u32_u32(u32 a, u32 b);\n#define mul_u32_u32 x68k_mul_u32_u32\n#endif\n#include <asm-generic/div64.h>')
replace('arch/m68k/68000/head.S', '_start:\n', '_start:\n#ifdef CONFIG_X68000\n movew #0x2700,%sr\n lea 8,%a0\n moveq #0,%d0\n moveb #253,%d0\n1: movel #x68k_fault_entry,(%a0)+\n dbra %d0,1b\n#endif\n')
replace('mm/percpu.c', 'char empty_str[] = "--------";', 'char empty_str[] __aligned(2) = "--------";')
# Avoid GCC's odd-offset clear.w of adjacent bools in this stack initializer.
replace('drivers/base/dd.c', '\tbool check_async;', '\tbool x68k_align_pad;\n\tbool check_async;')

# GCC 14 m68k can lower builtin memcpy in unaligned helpers to odd WORD/LONG
# accesses even with -m68000 -mstrict-align. Force byte accesses only for this BSP.
replace('include/vdso/unaligned.h', '#include <linux/compiler_types.h>\n', '#include <linux/compiler_types.h>\n#ifdef CONFIG_X68000\nstatic __always_inline void __x68k_unaligned_copy(void *dst, const void *src,\n                                                unsigned int n)\n{\n volatile unsigned char *d = dst;\n const volatile unsigned char *s = src;\n while (n--) *d++ = *s++;\n}\n#define __unaligned_copy __x68k_unaligned_copy\n#else\n#define __unaligned_copy __builtin_memcpy\n#endif\n')
p=root/'include/vdso/unaligned.h'; s=p.read_text()
s=s.replace('__builtin_memcpy(&__get_unaligned_val', '__unaligned_copy(&__get_unaligned_val')
s=s.replace('__builtin_memcpy((void *)(ptr)', '__unaligned_copy((void *)(ptr)')
p.write_text(s)

# Use the arch routines that explicitly align pointers. The builtin versions
# also emitted odd LONG accesses for kernfs's memcpy(s, "../", 4).
for name,args in [('memcpy','d, s, n'),('memset','d, c, n'),('memcmp','d, s, n')]:
 old=f'#define {name}({args}) __builtin_{name}({args})'
 replace('arch/m68k/include/asm/string.h',old,'#ifndef CONFIG_X68000\n'+old+'\n#endif')
# Optional boot milestones for real-hardware diagnosis (CONFIG_X68000_DIAG).
def mark(anchor, name, after=False, extra=''):
 call='#ifdef CONFIG_X68000_DIAG\n'+extra+'\tx68k_diag("'+name+'");\n#endif\n'
 replace('init/main.c', anchor, anchor+call if after else call+anchor)
replace('init/main.c','static noinline void __ref __noreturn rest_init(void)\n{','#ifdef CONFIG_X68000_DIAG\nvoid x68k_diag(const char *where);\nvoid x68k_diag_rate(void);\n#endif\nstatic noinline void __ref __noreturn rest_init(void)\n{')
mark('\tcalibrate_delay();\n','calibrated',after=True,extra='\tx68k_diag_rate();\n')
mark('\trcu_scheduler_starting();\n','rest_init')
mark('\tpid = kernel_thread(kthreadd, NULL, NULL, CLONE_FS | CLONE_FILES);\n','init cloned')
mark('\tcomplete(&kthreadd_done);\n','kthreadd cloned')
mark('\tschedule_preempt_disabled();\n\t/* Call into cpu_idle','first schedule')
mark('\tsmp_prepare_cpus(setup_max_cpus);\n','kernel_init_freeable')
mark('\tworkqueue_init();\n','workqueue_init done',after=True)
mark('\tpage_alloc_init_late();\n','before page_alloc_init_late')
# Optional per-stage cost of the timer tick (CONFIG_X68000_DIAG).
def stamp(file, anchor, n, after=True):
 call='#ifdef CONFIG_X68000_DIAG\n\tx68k_diag_stamp(%d);\n#endif\n' % n
 replace(file, anchor, anchor+call if after else call+anchor)
for f in ['kernel/time/tick-legacy.c','kernel/time/timer.c']:
 replace(f,'#include <linux/','#ifdef CONFIG_X68000_DIAG\nvoid x68k_diag_stamp(int n);\n#endif\n#include <linux/')
stamp('kernel/time/tick-legacy.c','\t\tupdate_wall_time();\n',0)
stamp('kernel/time/tick-legacy.c','\t\tupdate_wall_time();\n',5,after=False)
stamp('kernel/time/timer.c','\taccount_process_tick(p, user_tick);\n\trun_local_timers();\n',1)
stamp('kernel/time/timer.c','\t\tirq_work_tick();\n#endif\n',2)
replace('kernel/time/timer.c','\tsched_tick();\n','#ifdef CONFIG_X68000_DIAG\n\tx68k_diag_stamp(3);\n#endif\n\tsched_tick();\n#ifdef CONFIG_X68000_DIAG\n\tx68k_diag_stamp(4);\n#endif\n')
replace('arch/m68k/Kconfig','config HZ\n\tint\n\tdefault 1000 if CLEOPATRA\n','config HZ\n\tint\n\tdefault 1000 if CLEOPATRA\n\tdefault 50 if X68000\n')
