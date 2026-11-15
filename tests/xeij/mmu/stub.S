/* SPDX-License-Identifier: GPL-2.0 */
.text
.globl _start
_start:
 movew #0x2700,%sr
 moveq #0,%d0
 movec %d0,%vbr
 movec %d0,%cacr
 lea 0x3f0000,%sp
 lea 8,%a0
 moveq #0,%d0
 moveb #253,%d0
1: movel #fault,%a0@+
 dbra %d0,1b
 lea scc_setup,%a0
 lea 0xe98005,%a1
 moveq #15,%d0
2: moveb %a0@+,%a1@
 .rept 12
 nop
 .endr
 moveb %a0@+,%a1@
 .rept 12
 nop
 .endr
 dbra %d0,2b
 lea banner,%a0
 bsr puts
#ifdef PROBE_030
 lea tc_input,%a0
 pmove %a0@,%tc
 lea tc_output,%a0
 pmove %tc,%a0@
 movel tc_output,%d0
 movel %d0,0x900
 bsr hex
 lea newline,%a0
 bsr puts
 lea unsupported,%a0
 cmpil #0x00c00000,tc_output
 bne 3f
 lea supported,%a0
3: bsr puts
4: stop #0x2700
 bra 4b
#else
 jmp 0x1000
#endif
puts:
 moveb %a0@+,%d0
 beq 2f
1: btst #2,0xe98005
 beq 1b
 moveb %d0,0xe98007
 .rept 16
 nop
 .endr
 bra puts
2: rts
hex:
 moveq #7,%d1
1: roll #4,%d0
 movel %d0,%d2
 andib #15,%d2
 addib #'0',%d2
 cmpib #'9',%d2
 ble 2f
 addqb #7,%d2
2: btst #2,0xe98005
 beq 2b
 moveb %d2,0xe98007
 .rept 16
 nop
 .endr
 dbra %d1,1b
 rts
fault:
 movew #0x2700,%sr
 movel %sp,0x800
 moveml %d0-%d7/%a0-%a6,0x804
 lea faultmsg,%a0
 bsr puts
1: stop #0x2700
 bra 1b
.align 2
scc_setup:
 .byte 9,0xc0,4,0x44,1,0,3,0xc0,5,0x60,10,0,11,0x50,12,0,13,0,14,3,3,0xc1,5,0xea,9,0,1,0,0,0,0,0
banner: .asciz "\r\nX68K MMU bootstrap\r\n"
newline: .asciz "\r\n"
faultmsg: .asciz "\r\nMMU bootstrap FAULT (RAM 0x800 frame)\r\n"
supported: .asciz "PMMU030 TC readback OK\r\n"
unsupported: .asciz "PMMU030 TC readback unchanged: unsupported\r\n"
.align 2
tc_input: .long 0x00c00000
tc_output: .long 0x5a5a5a5a
.section .note.GNU-stack,"",@progbits
