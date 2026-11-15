/* SPDX-License-Identifier: GPL-2.0 */
/* Raw 68000 SCSI IPL, loaded by firmware at 0x2000. No Human68k calls.
 * IOCS S_READ ABI: D2=LBA,D3=count,D4=ID,D5=sector exponent,A1=buffer.
 */
.text
.globl _start
_start:
 bra.s entry
 .ascii "PRO68K"
 .word 1,512
 .long 0
/* Patched by make-standalone-media.py; offsets are part of format v1. */
kernel_lba: .long 0
kernel_bytes: .long 0
kernel_sectors: .long 0
kernel_sum: .long 0
 .org 0x40
entry:
 lea 0xf0000,%sp
 andil #7,%d4
 movel %d4,boot_id
 bsr serial_init
 lea msg_start,%a0
 bsr serial_puts
 movew #0x2000,%sr
 moveq #0,%d0
 moveb #0xf5,%d0
 moveq #0x25,%d1
 lea capacity,%a1
 trap #15
 tstl %d0
 bne error_io
 cmpil #512,capacity+4
 bne error_sector
 movel kernel_bytes,%d0
 cmpil #64,%d0
 blo error_header
 cmpil #0xb00000,%d0
 bhi error_header
 addil #511,%d0
 lsrl #8,%d0
 lsrl #1,%d0
 cmpl kernel_sectors,%d0
 bne error_header
 movel kernel_lba,%d2
 cmpil #4,%d2
 blo error_header
 addl %d2,%d0
 bcs error_header
 subql #1,%d0
 cmpl capacity,%d0
 bhi error_header
 movel kernel_sectors,%d6
 lea 0x100000,%a2
load_next:
 moveq #64,%d3
 cmpl %d3,%d6
 bhs chunk_ready
 movel %d6,%d3
chunk_ready:
 movel boot_id,%d4
 moveq #1,%d5
 movel %a2,%a1
 moveq #0,%d0
 moveb #0xf5,%d0
 moveq #0x21,%d1
 trap #15
 tstl %d0
 bne error_io
 addl %d3,%d2
 subl %d3,%d6
 movel %d3,%d0
 lsll #8,%d0
 lsll #1,%d0
 addal %d0,%a2
 tstl %d6
 bne load_next
 /* Add all padded big-endian longwords, matching the image builder. */
 lea 0x100000,%a0
 movel kernel_sectors,%d1
 lsll #7,%d1
 moveq #0,%d0
checksum:
 addl %a0@+,%d0
 subql #1,%d1
 bne checksum
 cmpl kernel_sum,%d0
 bne error_checksum
 cmpiw #0x46fc,0x100000
 bne error_header
 lea msg_enter,%a0
 bsr serial_puts
 movew #0x2700,%sr
 lea 0xf0000,%sp
 jmp 0x100000
error_io:
 lea msg_io,%a0
 bra fatal
error_sector:
 lea msg_sector,%a0
 bra fatal
error_header:
 lea msg_header,%a0
 bra fatal
error_checksum:
 lea msg_checksum,%a0
fatal:
 bsr serial_puts
 movew #0x2700,%sr
halt:
 stop #0x2700
 bra halt
/* No interrupts or OS services are required for SCC-A output. */
serial_wr:
 moveb %d0,0xe98005
 bsr delay
 moveb %d1,0xe98005
 bsr delay
 rts
delay:
 .rept 8
 nop
 .endr
 rts
serial_init:
 moveq #9,%d0
 moveb #0x80,%d1
 bsr serial_wr
 moveq #4,%d0
 moveb #0x44,%d1
 bsr serial_wr
 moveq #1,%d0
 moveq #0,%d1
 bsr serial_wr
 moveq #3,%d0
 moveb #0xc0,%d1
 bsr serial_wr
 moveq #5,%d0
 moveb #0x60,%d1
 bsr serial_wr
 moveq #10,%d0
 moveq #0,%d1
 bsr serial_wr
 moveq #11,%d0
 moveq #0x50,%d1
 bsr serial_wr
 moveq #12,%d0
 moveq #0,%d1
 bsr serial_wr
 moveq #13,%d0
 bsr serial_wr
 moveq #14,%d0
 moveq #3,%d1
 bsr serial_wr
 moveq #3,%d0
 moveb #0xc1,%d1
 bsr serial_wr
 moveq #5,%d0
 moveb #0xea,%d1
 bsr serial_wr
 moveq #9,%d0
 moveq #0,%d1
 bsr serial_wr
 rts
serial_puts:
 moveb %a0@+,%d0
 beq puts_done
puts_wait:
 btst #2,0xe98005
 beq puts_wait
 moveb %d0,0xe98007
 bsr delay
 bra serial_puts
puts_done:
 rts
msg_start: .asciz "PRO68K IPL: ROM -> Linux, SCSI 512, 78125 8N1\r\n"
msg_enter: .asciz "PRO68K IPL: checksum OK; entering Linux\r\n"
msg_io: .asciz "PRO68K IPL: SCSI read error; reset to retry\r\n"
msg_sector: .asciz "PRO68K IPL: need 512-byte sectors; reset\r\n"
msg_header: .asciz "PRO68K IPL: invalid kernel/header; reset\r\n"
msg_checksum: .asciz "PRO68K IPL: kernel checksum mismatch; reset\r\n"
.even
boot_id: .long 0
capacity: .space 8
.section .note.GNU-stack,"",@progbits
