#!/usr/bin/env python3
"""Add an independent Motorola-MMU X680x0 BSP to virgin Linux 7.3.4."""
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);project=Path(__file__).resolve().parents[2]
def change(file,old,new):
 p=root/file;s=p.read_text();assert old in s,(file,old);p.write_text(s.replace(old,new,1))
change('arch/m68k/Kconfig.machine','if M68KCLASSIC\n','if M68KCLASSIC\n\nconfig X68K_MMU\n\tbool "Sharp X680x0 MMU bring-up"\n\tdepends on MMU\n\tselect LEGACY_TIMER_TICK\n\n')
change('arch/m68k/Kbuild','obj-y\t\t\t\t+= kernel/ mm/','obj-y += kernel/ mm/\nobj-$(CONFIG_X68K_MMU) += x68k-mmu/')
p=root/'arch/m68k/x68k-mmu';p.mkdir(exist_ok=True);(p/'Makefile').write_text('obj-y += x68k-mmu.o\n');shutil.copy(project/'kernel/mmu/x68k-mmu.c',p/'x68k-mmu.c')
change('arch/m68k/include/uapi/asm/bootinfo.h','#define MACH_VIRT\t\t14','#define MACH_VIRT\t\t14\n#define MACH_X68K_MMU 15 /* local, not an upstream-assigned machine ID */')
change('arch/m68k/include/asm/irq.h','#if defined(CONFIG_COLDFIRE)','#if defined(CONFIG_X68K_MMU)\n#define NR_IRQS 80\n#elif defined(CONFIG_COLDFIRE)')
change('arch/m68k/kernel/setup_mm.c','\tdefault:\n\t\tpanic("No configuration setup");','#ifdef CONFIG_X68K_MMU\n\tcase MACH_X68K_MMU:\n\t\tconfig_BSP(NULL,0);\n\t\tbreak;\n#endif\n\tdefault:\n\t\tpanic("No configuration setup");')
change('arch/m68k/kernel/head.S','L(mmu_init_done):','''#ifdef CONFIG_X68K_MMU
 mmu_map #0x00e00000,#0x00e00000,#0x00200000,#_PAGE_NOCACHE_S
#endif
L(mmu_init_done):''')
change('arch/m68k/kernel/head.S','\tmovel\tARG1,%d0\n\tcmpib', '''\tmovel\tARG1,%d0
#ifdef CONFIG_X68K_MMU
 lea 0x00e98005,%a1
1: btst #2,%a1@
 jeq 1b
 moveb %d0,%a1@(2)
 jra L(serial_putc_done)
#endif
\tcmpib''')
