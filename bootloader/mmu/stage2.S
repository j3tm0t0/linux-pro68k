/* SPDX-License-Identifier: GPL-2.0 */
/* Loaded at 0x100000 by standalone IPL; linked for relocation to 0xb00000.
 * No firmware calls after entry. 68060-only handover, MMU initially disabled.
 */
#ifndef HAVE_INITRD
#define HAVE_INITRD 1
#endif
#ifndef KERNEL_IMAGE
#define KERNEL_IMAGE "/project/artifacts/linux-mmu-debian.bin"
#endif
#ifndef INITRD_IMAGE
#define INITRD_IMAGE "/project/artifacts/debian-stage1.cpio.gz"
#endif
#ifndef COMMAND_LINE
#define COMMAND_LINE "console=ttyX0,78125 loglevel=8 rdinit=/init"
#endif
.text
.globl _start
_start:
 movew #0x2700,%sr
 cpusha %bc
 moveq #0,%d0
 movec %d0,%cacr
 lea _start(%pc),%a0
 lea 0xb00000,%a1
 movel #(relocated_end-_start)/4,%d0
1: movel %a0@+,%a1@+
 subql #1,%d0
 bne 1b
 movel #relocated,%a0
 jmp %a0@
relocated:
 lea 0xbf0000,%sp
 moveq #0,%d0
 movec %d0,%vbr
 movec %d0,%tc
 movec %d0,%itt0
 movec %d0,%itt1
 movec %d0,%dtt0
 movec %d0,%dtt1
 #if HAVE_INITRD
 /* Save initrd first, before copying the overlapping kernel downwards. */
 lea 0x100000+(initrd_data-_start),%a0
 lea 0x14000000,%a1
 movel #(initrd_end-initrd_data+3)/4,%d0
2: movel %a0@+,%a1@+
 subql #1,%d0
 bne 2b
 #endif
 lea 0x100000+(kernel_data-_start),%a0
 lea 0x1000,%a1
 movel #(kernel_end-kernel_data+3)/4,%d0
3: movel %a0@+,%a1@+
 subql #1,%d0
 bne 3b
 /* Zero ELF BSS through _end, then append standard m68k bootinfo. */
 movel #KERNEL_END,%d0
 subl %a1,%d0
 lsrl #2,%d0
 beq 5f
4: clrl %a1@+
 subql #1,%d0
 bne 4b
5: lea bootinfo,%a0
 movel #(bootinfo_end-bootinfo)/4,%d0
6: movel %a0@+,%a1@+
 subql #1,%d0
 bne 6b
 lea message,%a0
7: moveb %a0@+,%d0
 beq 9f
8: btst #2,0xe98005
 beq 8b
 moveb %d0,0xe98007
 .rept 16
 nop
 .endr
 bra 7b
9: jmp 0x1000
.balign 4
bootinfo:
 .word 1,8
 .long 15
 .word 2,8
 .long 8
 .word 3,8
 .long 8
 .word 4,8
 .long 8
 .word 5,12
 .long 0,0xc00000
 .word 5,12
 .long 0x10000000,0x08000000
 #if HAVE_INITRD
 .word 6,12
 .long 0x14000000,initrd_end-initrd_data
 #endif
 .word 7,cmd_end-cmd+4
cmd: .asciz COMMAND_LINE
 .balign 4
cmd_end:
 .word 0,4
bootinfo_end:
#if HAVE_INITRD
message: .asciz "\r\nMMU media: relocated; Debian initrd ready; entering Linux\r\n"
#else
message: .asciz "\r\nMMU media: relocated; no initrd; entering Linux\r\n"
#endif
.balign 4
relocated_end:
kernel_data:
 .incbin KERNEL_IMAGE
kernel_end:
.balign 4
initrd_data:
 #if HAVE_INITRD
 .incbin INITRD_IMAGE
 #endif
initrd_end:
.balign 4
.section .note.GNU-stack,"",@progbits
