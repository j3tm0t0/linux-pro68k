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
/* Early bring-up fatal handler: preserve the raw 68000 frame in RAM for debugger. */
.globl x68k_fault_entry
x68k_fault_entry:
 movew #0x2700,%sr
 movel %sp,0x800
 moveml %d0-%d7/%a0-%a6,0x804
1: btst #2,0xe98005
 beq 1b
 moveb #'!',0xe98007
2: stop #0x2700
 bra 2b
