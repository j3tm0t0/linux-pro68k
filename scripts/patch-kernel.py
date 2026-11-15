#!/usr/bin/env python3
"""Apply the local BSP to a fresh Linux 7.3.4 source tree (fail on drift)."""
import pathlib, sys, shutil
root=pathlib.Path(sys.argv[1]); project=pathlib.Path(__file__).resolve().parents[1]
def replace(file, old, new):
 p=root/file; s=p.read_text(); assert old in s, (file,old); p.write_text(s.replace(old,new,1))
replace('arch/m68k/Kconfig.machine','if M68KCLASSIC\n','if M68KCLASSIC\n\nconfig X68000\n\tbool "Sharp X68000 noMMU bring-up"\n\tdepends on !MMU\n\tselect FB\n\tselect FB_CFB_FILLRECT\n\tselect FB_CFB_COPYAREA\n\tselect FB_CFB_IMAGEBLIT\n\tselect FB_IOMEM_FOPS\n\nconfig X68000_BAUD\n\tint "SCC-A boot baud rate"\n\tdepends on X68000\n\tdefault 78125\n\trange 1200 78125\n\n')
replace('arch/m68k/68000/Makefile','obj-y\t\t\t+= entry.o ints.o timers.o m68328.o','obj-y += entry.o\nifeq ($(CONFIG_X68000),y)\nobj-y += x68k.o x68k-entry.o x68k-video.o x68k-keyboard.o x68k-blit.o\nelse\nobj-y += ints.o timers.o m68328.o\nendif')
for f in ['x68k.c','x68k-entry.S','x68k-video.c','x68k-keyboard.c','x68k-blit.S']: shutil.copy(project/'kernel'/f,root/'arch/m68k/68000'/f)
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

replace('arch/m68k/68000/head.S', '_start:\n', '_start:\n#ifdef CONFIG_X68000\n movew #0x2700,%sr\n lea 8,%a0\n moveq #0,%d0\n moveb #253,%d0\n1: movel #x68k_fault_entry,(%a0)+\n dbra %d0,1b\n#endif\n')
replace('mm/percpu.c', 'char empty_str[] = "--------";', 'char empty_str[] __aligned(2) = "--------";')
# Avoid GCC's odd-offset clear.w of adjacent bools in this stack initializer.
replace('drivers/base/dd.c', '\tbool check_async;', '\tbool x68k_align_pad;\n\tbool check_async;')
