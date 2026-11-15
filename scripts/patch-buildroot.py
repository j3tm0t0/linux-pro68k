#!/usr/bin/env python3
"""68000 ABI flags must reach libc and BusyBox, including final link."""
import pathlib,sys
root=pathlib.Path(sys.argv[1]);p=root/'package/Makefile.in';s=p.read_text()
marker='# pro68k: consistent noMMU m68k ABI and aligned byte stores'
if marker not in s:
 anchor='TARGET_CFLAGS = $(TARGET_CPPFLAGS) $(TARGET_ABI) $(TARGET_OPTIMIZATION)'
 assert anchor in s
 block=marker+'\nifeq ($(BR2_m68k_68000),y)\nTARGET_ABI += -msep-data -fno-store-merging\nendif\n\n'
 s=s.replace(anchor,block+anchor,1);p.write_text(s)
