#!/bin/sh
set -eu
for mode in probe030 linux; do
 flags=
 if [ "$mode" = probe030 ]; then flags=-DPROBE_030; fi
 m68k-linux-gnu-gcc -m68030 -nostdlib -static -Wl,--build-id=none -Wl,-Ttext=0x300000 $flags -o /project/artifacts/$mode-stub.elf /project/tests/xeij/mmu/stub.S
 m68k-linux-gnu-objcopy -O binary /project/artifacts/$mode-stub.elf /project/artifacts/$mode-stub.bin
done
