/* SPDX-License-Identifier: GPL-2.0 */
/* Packed 1bpp rows -> text plane, fixed 128-byte destination stride.
 * Avoid read/modify/write of VRAM; 68000 only, never unaligned word access.
 */
.text
.globl x68k_blit_rows
x68k_blit_rows:
 moveml %d2-%d5,%sp@-
 movel %sp@(20),%a0
 movel %sp@(24),%a1
 movel %sp@(28),%d2
 movel %sp@(32),%d3
 movel %sp@(36),%d4
 moveq #0,%d1
 moveb #128,%d1
 subl %d2,%d1
 subql #1,%d3
 movel %a1,%d0
 movel %a0,%d5
 orl %d5,%d0
 orl %d2,%d0
 andil #3,%d0
 beq .Llong
 btst #0,%d0
 beq .Lword
 subql #1,%d2
.Lbyte_row:
 movel %d2,%d5
.Lbyte:
 moveb %a1@+,%d0
 eorb %d4,%d0
 moveb %d0,%a0@+
 dbra %d5,.Lbyte
 addal %d1,%a0
 dbra %d3,.Lbyte_row
 bra .Ldone
.Lword:
 lsrl #1,%d2
 subql #1,%d2
.Lword_row:
 movel %d2,%d5
.Lword_loop:
 movew %a1@+,%d0
 eorw %d4,%d0
 movew %d0,%a0@+
 dbra %d5,.Lword_loop
 addal %d1,%a0
 dbra %d3,.Lword_row
 bra .Ldone
.Llong:
 lsrl #2,%d2
 subql #1,%d2
.Llong_row:
 movel %d2,%d5
.Llong_loop:
 movel %a1@+,%d0
 eorl %d4,%d0
 movel %d0,%a0@+
 dbra %d5,.Llong_loop
 addal %d1,%a0
 dbra %d3,.Llong_row
.Ldone:
 moveml %sp@+,%d2-%d5
 rts
.section .note.GNU-stack,"",@progbits
