#NO_APP
	.file	"unaligned-copy.c"
	.text
	.align	2
	.globl	store16
	.type	store16, @function
store16:
	move.l 4(%sp),%a0
	move.w 10(%sp),(%a0)
	rts
	.size	store16, .-store16
	.align	2
	.globl	store32
	.type	store32, @function
store32:
	move.l 4(%sp),%a0
	move.l 8(%sp),(%a0)
	rts
	.size	store32, .-store32
	.align	2
	.globl	store64
	.type	store64, @function
store64:
	move.l 4(%sp),%a0
	move.l 8(%sp),%d0
	move.l 12(%sp),%d1
	move.l %d0,(%a0)
	move.l %d1,4(%a0)
	rts
	.size	store64, .-store64
	.align	2
	.globl	load16
	.type	load16, @function
load16:
	move.l 4(%sp),%a0
	move.w (%a0),%d0
	rts
	.size	load16, .-load16
	.align	2
	.globl	load32
	.type	load32, @function
load32:
	move.l 4(%sp),%a0
	move.l (%a0),%d0
	rts
	.size	load32, .-load32
	.align	2
	.globl	load64
	.type	load64, @function
load64:
	move.l 4(%sp),%a0
	move.l (%a0),%d0
	move.l 4(%a0),%d1
	rts
	.size	load64, .-load64
	.align	2
	.globl	inquiry_cdb
	.type	inquiry_cdb, @function
inquiry_cdb:
	link.w %fp,#-16
	clr.l -15(%fp)
	clr.b -11(%fp)
	move.b #18,-16(%fp)
	move.b 15(%fp),-12(%fp)
	pea -16(%fp)
	move.l 8(%fp),%a0
	jsr (%a0)
	addq.l #4,%sp
	unlk %fp
	rts
	.size	inquiry_cdb, .-inquiry_cdb
	.align	2
	.globl	copy_parent
	.type	copy_parent, @function
copy_parent:
	move.l 4(%sp),%a0
	move.l #774778624,(%a0)
	rts
	.size	copy_parent, .-copy_parent
	.ident	"GCC: (Debian 14.2.0-19) 14.2.0"
	.section	.note.GNU-stack,"",@progbits
