#!/usr/bin/env python3
"""Wire the graphic VRAM frame buffer (kernel/mmu/x68k-mmu-fb.c) into the MMU BSP."""
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);project=Path(__file__).resolve().parents[2]
p=root/'arch/m68k/Kconfig.machine';s=p.read_text()
if 'config X68K_MMU_FB\n' not in s:
 s+='\nconfig X68K_MMU_FB\n\tbool "X680x0 MMU graphic VRAM frame buffer"\n\tdepends on X68K_MMU && FB\n\tselect FB_SYSMEM_HELPERS_DEFERRED\n'
 p.write_text(s)
p=root/'arch/m68k/x68k-mmu/Makefile';s=p.read_text()
if 'x68k-mmu-fb.o' not in s:
 p.write_text(s+'obj-$(CONFIG_X68K_MMU_FB) += x68k-mmu-fb.o\n')
shutil.copyfile(project/'kernel/mmu/x68k-mmu-fb.c',root/'arch/m68k/x68k-mmu/x68k-mmu-fb.c')
