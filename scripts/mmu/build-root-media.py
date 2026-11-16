#!/usr/bin/env python3
"""Build a new ROM IPL disk with normal MMU kernel and optional small initrd.
Run inside the owned build container; never install over an existing disk.
"""
from pathlib import Path
import argparse,hashlib,json,subprocess,os
from stage2_layout import verify
r=Path(__file__).resolve().parents[2];os.chdir(r)
p=argparse.ArgumentParser();p.add_argument('--kernel',type=Path,default=r/'artifacts/linux-mmu-root.bin');p.add_argument('--system-map',type=Path,default=r/'artifacts/System-mmu-root.map');p.add_argument('--initrd',type=Path);p.add_argument('--command-line',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
a.output=a.output.resolve(strict=False) if not a.output.is_symlink() else a.output
stem=a.output.with_suffix('');outputs=[a.output,a.output.with_suffix('.json'),Path(str(stem)+'.root.json'),Path(str(stem)+'.h'),Path(str(stem)+'.elf'),Path(str(stem)+'.bin')]
for path in outputs:
 if path.exists() or path.is_symlink():p.error('output already exists: '+str(path))
cmd=a.command_line.read_text(encoding='ascii').strip() if a.command_line else 'console=ttyX0,78125 loglevel=8 root=/dev/sdb rootfstype=ext2 rootwait rw init=/sbin/pro68k-init x68k_scsi_write_id=1'
if not cmd or len(cmd)>255 or any(c in cmd for c in '\0\r\n'):p.error('kernel command line must be 1..255 ASCII characters without NUL/CR/LF')
try:cmd.encode('ascii')
except UnicodeEncodeError:p.error('command line must be ASCII')
ends=[int(line.split()[0],16) for line in a.system_map.read_text().splitlines() if line.endswith(' _end')]
if len(ends)!=1:p.error('expected exactly one _end in matching System.map')
end=ends[0];kernel=a.kernel.read_bytes();initrd=a.initrd.read_bytes() if a.initrd else b''
if end%4096 or len(kernel)<64 or 0x1000+((len(kernel)+3)&~3)>end or end+4096>0x300000:p.error('kernel/BSS/bootinfo exceeds supported low-RAM layout')
if a.initrd and (not initrd or len(initrd)>0x4000000):p.error('initrd must be nonempty and <=64MiB')
# Code+bootinfo are well under64KiB; reject too-large payload before compilation.
if len(kernel)+len(initrd)+0x10000>0xa00000:p.error('combined payload would reach relocation area; use disk root')
a.output.parent.mkdir(parents=True,exist_ok=True)
header,elf,binary=outputs[3:]
with header.open('x') as f:
 f.write('#define KERNEL_END '+hex(end)+'\n#define HAVE_INITRD '+str(int(a.initrd is not None))+'\n#define KERNEL_IMAGE '+json.dumps(str(a.kernel.resolve()))+'\n#define COMMAND_LINE '+json.dumps(cmd)+'\n')
 if a.initrd:f.write('#define INITRD_IMAGE '+json.dumps(str(a.initrd.resolve()))+'\n')
subprocess.run(['m68k-linux-gnu-gcc','-m68060','-nostdlib','-static','-Wl,--build-id=none','-Wl,-Ttext=0xb00000','-include',str(header),'-o',str(elf),str(r/'bootloader/mmu/stage2.S')],check=True)
subprocess.run(['m68k-linux-gnu-objcopy','-O','binary',str(elf),str(binary)],check=True)
if binary.stat().st_size>0xa00000:raise ValueError('payload overlaps relocated stage2')
layout=verify(elf,binary,kernel,initrd,cmd)
subprocess.run(['make','-C',str(r/'bootloader/standalone'),'AS=m68k-linux-gnu-as','LD=m68k-linux-gnu-ld','OBJCOPY=m68k-linux-gnu-objcopy'],check=True)
subprocess.run(['python3',str(r/'scripts/make-standalone-media.py'),'--ipl',str(r/'artifacts/pro68k-ipl.bin'),'--kernel',str(binary),'--output',str(a.output),'--size-mib','8'],check=True)
result={'layout':layout,'command_line':cmd,'kernel_end':hex(end),'kernel_sha256':hashlib.sha256(kernel).hexdigest(),'initrd':str(a.initrd) if a.initrd else None,'BI_RAMDISK':bool(a.initrd),'initrd_sha256':hashlib.sha256(initrd).hexdigest() if a.initrd else None,'stage2_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),'media_sha256':hashlib.sha256(a.output.read_bytes()).hexdigest(),'entry':'ROM -> standalone IPL -> relocated 68060 stage2 -> normal MMU Linux block root'}
with outputs[2].open('x') as f:f.write(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
