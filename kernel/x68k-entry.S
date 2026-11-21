/* SPDX-License-Identifier: GPL-2.0 */
#include <linux/linkage.h>
#include <asm/entry.h>
#include <asm/asm-offsets.h>
.text
.globl x68k_timer_entry
x68k_timer_entry:
 SAVE_ALL_INT
 movel %sp,%sp@-
 pea 0x45:w
 jsr process_int
 addql #8,%sp
 jmp ret_from_exception
.globl x68k_scc_entry
x68k_scc_entry:
 SAVE_ALL_INT
 movel %sp,%sp@-
 pea 0x70:w
 jsr process_int
 addql #8,%sp
 jmp ret_from_exception
.globl x68k_kbd_entry
x68k_kbd_entry:
 SAVE_ALL_INT
 movel %sp,%sp@-
 pea 0x4c:w
 jsr process_int
 addql #8,%sp
 jmp ret_from_exception
/* MFP GPIP2: the front power switch was turned off. */
.globl x68k_power_entry
x68k_power_entry:
 SAVE_ALL_INT
 movel %sp,%sp@-
 pea 0x42:w
 jsr process_int
 addql #8,%sp
 jmp ret_from_exception
/* Vector 0x6c: internal MB89352 SPC (level 1). Real hardware raises it even
 * with SCTL interrupts disabled; XEiJ does not. */
.globl x68k_spc_entry
x68k_spc_entry:
 SAVE_ALL_INT
 movel %sp,%sp@-
 pea 0x6c:w
 jsr process_int
 addql #8,%sp
 jmp ret_from_exception
/* Fatal handler for every vector without its own entry. One 8-byte stub per
 * vector (2-255) pushes its number, so the report can name it. The raw frame
 * and registers stay in RAM for the debugger: SP of the 68000 frame at 0x800,
 * D0-D7/A0-A6 at 0x804 and USP at 0x840 (scripts/diagnose-fault.py). */
.globl x68k_fault_stubs
x68k_fault_stubs:
 .set vec,2
 .rept 254
 movew #vec,%sp@-
 braw x68k_fault_common
 .set vec,vec+1
 .endr
/* head.S installs this before trap_init(); the report shows vector 00. */
.globl x68k_fault_entry
x68k_fault_entry:
 movew #0,%sp@-
x68k_fault_common:
 movew #0x2700,%sr
 moveml %d0-%d7/%a0-%a6,0x804
 movel %usp,%a0
 movel %a0,0x840
 movel %sp,%a0
 movew %a0@+,%d0
 movel %a0,0x800
 andl #0xffff,%d0
 movel %a0,%sp@-
 movel %d0,%sp@-
 jsr x68k_fault_report
 addql #8,%sp
1: btst #2,0xe98005
 beq 1b
 moveb #'!',0xe98007
2: stop #0x2700
 bra 2b
