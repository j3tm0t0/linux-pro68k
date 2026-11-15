/* SPDX-License-Identifier: GPL-2.0 */
.text
.globl _start
_start:
 lea stack_top,%sp
 movel %a2,cmdline
 lea 16(%a0),%a0
 subal %a0,%a1
 movel %a1,-(%sp)
 movel %a0,-(%sp)
 .word 0xff4a
 addql #8,%sp
 movel cmdline,-(%sp)
 jsr loader_main
 movew %d0,-(%sp)
 .word 0xff4c
/* Copied to low RAM after DOS has finished. No C runtime or OS calls. */
.globl handover_start, handover_end
handover_start:
 movew #0x2700,%sr
 lea 0x100000,%a1
 /* memmove: source may overlap destination. */
 cmpal %a0,%a1
 bls 2f
 addal %d0,%a0
 addal %d0,%a1
1: moveb -(%a0),-(%a1)
 subql #1,%d0
 bne 1b
 bra 4f
2: moveb (%a0)+,(%a1)+
 subql #1,%d0
 bne 2b
4: lea 0xf0000,%sp
 jmp 0x100000
handover_end:
.bss
.even
cmdline: .skip 4
.skip 8192
stack_top:
