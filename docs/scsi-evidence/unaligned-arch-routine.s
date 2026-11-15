#NO_APP
	.file	"unaligned-copy.c"
	.text
	.align	2
	.globl	store16
	.type	store16, @function
store16:
	link.w %fp,#-4
	move.w 14(%fp),-2(%fp)
	pea 2.w
	pea -2(%fp)
	move.l 8(%fp),-(%sp)
	jsr memcpy
	lea (12,%sp),%sp
	unlk %fp
	rts
	.size	store16, .-store16
	.align	2
	.globl	store32
	.type	store32, @function
store32:
	link.w %fp,#0
	pea 4.w
	pea 12(%fp)
	move.l 8(%fp),-(%sp)
	jsr memcpy
	lea (12,%sp),%sp
	unlk %fp
	rts
	.size	store32, .-store32
	.align	2
	.globl	store64
	.type	store64, @function
store64:
	link.w %fp,#0
	pea 8.w
	pea 12(%fp)
	move.l 8(%fp),-(%sp)
	jsr memcpy
	lea (12,%sp),%sp
	unlk %fp
	rts
	.size	store64, .-store64
	.align	2
	.globl	load16
	.type	load16, @function
load16:
	link.w %fp,#-4
	pea 2.w
	move.l 8(%fp),-(%sp)
	pea -2(%fp)
	jsr memcpy
	lea (12,%sp),%sp
	move.w -2(%fp),%d0
	unlk %fp
	rts
	.size	load16, .-load16
	.align	2
	.globl	load32
	.type	load32, @function
load32:
	link.w %fp,#-4
	pea 4.w
	move.l 8(%fp),-(%sp)
	pea -4(%fp)
	jsr memcpy
	lea (12,%sp),%sp
	move.l -4(%fp),%d0
	unlk %fp
	rts
	.size	load32, .-load32
	.align	2
	.globl	load64
	.type	load64, @function
load64:
	link.w %fp,#-8
	pea 8.w
	move.l 8(%fp),-(%sp)
	pea -8(%fp)
	jsr memcpy
	lea (12,%sp),%sp
	move.l -8(%fp),%d0
	move.l -4(%fp),%d1
	unlk %fp
	rts
	.size	load64, .-load64
	.align	2
	.globl	inquiry_cdb
	.type	inquiry_cdb, @function
inquiry_cdb:
	lea (-16,%sp),%sp
	move.l %a2,-(%sp)
	move.l %d2,-(%sp)
	move.l 32(%sp),%d2
	pea 6.w
	clr.l -(%sp)
	lea (16,%sp),%a2
	move.l %a2,-(%sp)
	jsr memset
	move.b #18,20(%sp)
	move.b %d2,24(%sp)
	move.l %a2,-(%sp)
	move.l 44(%sp),%a0
	jsr (%a0)
	lea (16,%sp),%sp
	move.l (%sp)+,%d2
	move.l (%sp)+,%a2
	lea (16,%sp),%sp
	rts
	.size	inquiry_cdb, .-inquiry_cdb
	.section	.rodata.str1.1,"aMS",@progbits,1
.LC0:
	.string	"../"
	.text
	.align	2
	.globl	copy_parent
	.type	copy_parent, @function
copy_parent:
	pea 4.w
	pea .LC0
	move.l 12(%sp),-(%sp)
	jsr memcpy
	lea (12,%sp),%sp
	rts
	.size	copy_parent, .-copy_parent
	.ident	"GCC: (Debian 14.2.0-19) 14.2.0"
	.section	.note.GNU-stack,"",@progbits
