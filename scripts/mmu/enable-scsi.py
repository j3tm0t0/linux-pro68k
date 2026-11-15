#!/usr/bin/env python3
"""Wire the shared opt-in-RW MB89352 driver into the independent MMU BSP."""
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);project=Path(__file__).resolve().parents[2]
p=root/'arch/m68k/Kconfig.machine';s=p.read_text()
if 'config X68K_MMU_SCSI\n' not in s:
 s+='\nconfig X68K_MMU_SCSI\n\tbool "X680x0 MMU internal MB89352 PIO SCSI"\n\tdepends on X68K_MMU && SCSI\n'
 p.write_text(s)
p=root/'arch/m68k/x68k-mmu/Makefile';s=p.read_text()
if 'x68k-scsi.o' not in s:
 p.write_text(s+'obj-$(CONFIG_X68K_MMU_SCSI) += x68k-scsi.o\n')
shutil.copyfile(project/'kernel/x68k-scsi.c',root/'arch/m68k/x68k-mmu/x68k-scsi.c')
