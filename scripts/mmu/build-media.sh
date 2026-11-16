#!/bin/sh
set -eu
cd /project
end=$(awk '$3=="_end" {print "0x"$1}' artifacts/System-mmu-debian.map)
python3 - "$end" <<'PY'
from pathlib import Path
import sys
end=int(sys.argv[1],16);kernel=Path('artifacts/linux-mmu-debian.bin').stat().st_size
assert end%4096==0 and 64<=kernel and 0x1000+((kernel+3)&~3)<=end
assert end+4096<=0x300000, "kernel/bootinfo exceeds supported low-RAM layout"
assert 0<Path('artifacts/debian-stage1.cpio.gz').stat().st_size<=0x4000000
PY
m68k-linux-gnu-gcc -m68060 -nostdlib -static -Wl,--build-id=none -Wl,-Ttext=0xb00000 -DKERNEL_END="$end" -o artifacts/mmu-media-stage2.elf bootloader/mmu/stage2.S
m68k-linux-gnu-objcopy -O binary artifacts/mmu-media-stage2.elf artifacts/mmu-media-stage2.bin
python3 - <<'PY2'
from pathlib import Path
assert 0x100000+Path('artifacts/mmu-media-stage2.bin').stat().st_size<=0xb00000, 'payload overlaps stage2 relocation region'
import sys
sys.path.insert(0,'/project/scripts/mmu')
from stage2_layout import verify
verify(Path('artifacts/mmu-media-stage2.elf'),Path('artifacts/mmu-media-stage2.bin'),Path('artifacts/linux-mmu-debian.bin').read_bytes(),Path('artifacts/debian-stage1.cpio.gz').read_bytes(),'console=ttyX0,78125 loglevel=8 rdinit=/init')
PY2
make -C bootloader/standalone AS=m68k-linux-gnu-as LD=m68k-linux-gnu-ld OBJCOPY=m68k-linux-gnu-objcopy
python3 scripts/make-standalone-media.py --ipl artifacts/pro68k-ipl.bin --kernel artifacts/mmu-media-stage2.bin --output artifacts/mmu-debian-scsi0.hds --size-mib 16
