/* SPDX-License-Identifier: GPL-2.0 */
/* libc-free normal ELF PID1: fork and survive an isolated user page fault. */
.text
.globl _start
_start:
 moveq #4,%d0
 moveq #1,%d1
 lea started,%a0
 movel %a0,%d2
 movel #started_end-started,%d3
 trap #0
 moveq #20,%d0
 trap #0
 cmpil #1,%d0
 bne fail
 moveq #2,%d0
 trap #0
 tstl %d0
 beq child
 bmi fail
 movel %d0,%d1
 lea status,%a0
 movel %a0,%d2
 moveq #0,%d3
 moveq #0,%d4
 moveq #114,%d0
 trap #0
 tstl %d0
 bmi fail
 movel status,%d0
 andil #127,%d0
 cmpil #11,%d0
 bne fail
 lea passed,%a0
 movel #passed_end-passed,%d3
 bra print
fail:
 lea failed,%a0
 movel #failed_end-failed,%d3
print:
 moveq #4,%d0
 moveq #1,%d1
 movel %a0,%d2
 trap #0
idle:
 moveq #29,%d0
 trap #0
 bra idle
child:
 movel 0x40000000,%d0
 moveq #1,%d0
 moveq #42,%d1
 trap #0
 bra child
.section .rodata
started: .ascii "MMU ELF init: PID1 entry (normal ELF, no bFLT)\n"
started_end:
passed: .ascii "MMU ELF init: fork + child SIGSEGV isolation PASS\n"
passed_end:
failed: .ascii "MMU ELF init: isolation test FAILED\n"
failed_end:
.data
.align 2
status: .long 0
.section .note.GNU-stack,"",@progbits
