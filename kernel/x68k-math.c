// SPDX-License-Identifier: GPL-2.0
/*
 * 64-bit arithmetic helpers for a plain MC68000 (#44).
 *
 * The 68000 has only 16x16->32 multiply (mulu.w) and 32/16 divide (divu.w).
 * Linux's generic helpers fall back to bit-at-a-time loops, and the timer
 * tick (timekeeping, PELT, EEVDF) calls them many times per tick. At 16 MHz
 * with kernel data in the slower expansion RAM, the tick took longer than its
 * 10 ms period and nothing else ran. These versions use the 16-bit hardware
 * instructions instead.
 *
 * div64_32_generic() below is copied from lib/math/div64.c:
 *   Copyright (C) 2003 Bernardo Innocenti <bernie@develer.com>
 *   Based on former do_div() implementation from asm-parisc/div64.h:
 *     Copyright (C) 1999 Hewlett-Packard Co
 *     Copyright (C) 1999 David Mosberger-Tang <davidm@hpl.hp.com>
 */
#include <linux/array_size.h>
#include <linux/types.h>
#include <linux/export.h>
#include <linux/init.h>
#include <linux/printk.h>
#include <linux/math64.h>

/*
 * 32x32->64 from four mulu.w: (ah*bh << 32) + ((al*bh + ah*bl) << 16) + al*bl.
 * Written in assembly because the C form calls 64-bit shift helpers.
 */
asm (
"	.text\n"
"	.even\n"
"	.globl	x68k_mul_u32_u32\n"
"	.type	x68k_mul_u32_u32,@function\n"
"x68k_mul_u32_u32:\n"
"	movem.l	%d2-%d4,-(%sp)\n"
"	move.l	16(%sp),%d0\n"		/* a */
"	move.l	20(%sp),%d1\n"		/* b */
"	move.l	%d0,%d2\n"
"	mulu.w	%d1,%d2\n"		/* al*bl */
"	move.l	%d0,%d3\n"
"	swap	%d3\n"
"	move.w	%d3,%d4\n"		/* ah */
"	mulu.w	%d1,%d3\n"		/* ah*bl */
"	swap	%d1\n"
"	mulu.w	%d1,%d0\n"		/* al*bh */
"	mulu.w	%d1,%d4\n"		/* ah*bh */
"	add.l	%d3,%d0\n"		/* middle sum, may carry into bit 48 */
"	bcc.s	1f\n"
"	add.l	#0x10000,%d4\n"
"1:	move.l	%d0,%d3\n"
"	clr.w	%d3\n"
"	swap	%d3\n"			/* middle >> 16 */
"	swap	%d0\n"
"	clr.w	%d0\n"			/* middle << 16 */
"	add.l	%d0,%d2\n"
"	addx.l	%d3,%d4\n"
"	move.l	%d4,%d0\n"		/* high word of the result */
"	move.l	%d2,%d1\n"		/* low word */
"	movem.l	(%sp)+,%d2-%d4\n"
"	rts\n"
"	.size	x68k_mul_u32_u32,.-x68k_mul_u32_u32\n"
);
EXPORT_SYMBOL(x68k_mul_u32_u32);

/* Low 64 bits of a 64x64 product, as gcc expects from libgcc. */
long long __muldi3(long long a, long long b);
long long __muldi3(long long a, long long b)
{
	u64 ua = a, ub = b;
	u32 al = ua, ah = ua >> 32, bl = ub, bh = ub >> 32;

	return x68k_mul_u32_u32(al, bl) + ((u64)(ah * bl + al * bh) << 32);
}
EXPORT_SYMBOL(__muldi3);

/* (r << 16 | digit) / base with r < base <= 0xffff, so the quotient fits. */
static inline u32 divu16(u32 *r, u32 digit, u32 base)
{
	u32 x = (*r << 16) | (digit & 0xffff);

	asm ("divu.w %1,%0" : "+d" (x) : "d" (base));
	*r = x >> 16;
	return x & 0xffff;
}

#ifdef CONFIG_X68000_DIAG
/* The generic algorithm from lib/math/div64.c, kept as the self-test reference. */
static u32 div64_32_generic(u64 *n, u32 base)
{
	u64 rem = *n, b = base, res = 0, d = 1;
	u32 high = rem >> 32;

	if (high >= base) {
		high /= base;
		res = (u64)high << 32;
		rem -= (u64)(high * base) << 32;
	}
	while ((s64)b > 0 && b < rem) {
		b = b + b;
		d = d + d;
	}
	do {
		if (rem >= b) {
			rem -= b;
			res += d;
		}
		b >>= 1;
		d >>= 1;
	} while (d);
	*n = res;
	return rem;
}
#endif

/*
 * (hi:lo) / base for hi < base, so the quotient fits in 32 bits: one
 * shift-and-subtract step per quotient bit, on 32-bit registers.
 */
static inline u32 div_6432(u32 hi, u32 lo, u32 base, u32 *rem)
{
	u32 count = 31;

	asm ("1:	add.l	%1,%1\n"
	     "	addx.l	%0,%0\n"
	     "	bcs.s	2f\n"
	     "	cmp.l	%3,%0\n"
	     "	bcs.s	3f\n"
	     "2:	sub.l	%3,%0\n"
	     "	addq.l	#1,%1\n"
	     "3:	dbra	%2,1b\n"
	     : "+d" (hi), "+d" (lo), "+d" (count) : "d" (base) : "cc");
	*rem = hi;
	return lo;
}

/* Overrides the weak lib/math/div64.c version: *n /= base, return remainder. */
uint32_t __div64_32(uint64_t *n, uint32_t base)
{
	u64 v = *n;
	u32 hi = v >> 32, lo = v, r = 0, q3, q2, q1, q0, qhi = 0;

	if (base > 0xffff) {
		if (hi >= base) {
			qhi = hi / base;
			hi %= base;
		}
		q0 = div_6432(hi, lo, base, &r);
		*n = ((u64)qhi << 32) | q0;
		return r;
	}
	q3 = divu16(&r, hi >> 16, base);
	q2 = divu16(&r, hi, base);
	q1 = divu16(&r, lo >> 16, base);
	q0 = divu16(&r, lo, base);
	*n = ((u64)((q3 << 16) | q2) << 32) | ((q1 << 16) | q0);
	return r;
}
EXPORT_SYMBOL(__div64_32);

#ifdef CONFIG_X68000_DIAG
/* Compare with independent bit-serial references over pseudo-random inputs. */
static u64 ref_mul(u64 a, u64 b)
{
	u64 r = 0;

	while (b) {
		if (b & 1)
			r += a;
		a <<= 1;
		b >>= 1;
	}
	return r;
}

static int __init x68k_math_selftest(void)
{
	static const u32 bases[] = { 1, 2, 0xfffe, 0xffff, 0x10000, 0x10001, 0xfffffffe, 0xffffffff };
	u32 seed = 0x12345678, i, j, bad = 0;

	/* Divisor boundaries, with the high word just below, at and above the divisor. */
	for (j = 0; j < ARRAY_SIZE(bases); ++j) {
		u32 b = bases[j], his[] = { 0, b - 1, b, 0xffffffff };
		int h;

		for (h = 0; h < 4; ++h) {
			u64 a = ((u64)his[h] << 32) | 0xfedcba98, n = a, q = a;
			u32 rem = __div64_32(&n, b);

			if (div64_32_generic(&q, b) != rem || n != q || ref_mul(n, b) + rem != a)
				++bad;
		}
	}

	for (i = 0; i < 3000; ++i) {
		u64 a, b, n, q;
		u32 base, rem, k;

		seed = seed * 1664525 + 1013904223; a = (u64)seed << 32;
		seed = seed * 1664525 + 1013904223; a |= seed;
		seed = seed * 1664525 + 1013904223; b = (u64)seed << 32;
		seed = seed * 1664525 + 1013904223; b |= seed;
		/* Exercise short operands and the 16-bit divisor boundary too. */
		k = i % 6;
		if (k == 1) a >>= 40;
		if (k == 2) b >>= 48;
		base = (u32)b >> (k * 3);
		if (k == 3) base &= 0xffff;
		if (k == 4) base = 0xffff + (i & 3);
		if (!base) base = 1;
		if (x68k_mul_u32_u32((u32)a, (u32)b) != ref_mul((u32)a, (u32)b)) ++bad;
		if ((u64)__muldi3(a, b) != ref_mul(a, b)) ++bad;
		n = a; q = a;
		rem = __div64_32(&n, base);
		if (div64_32_generic(&q, base) != rem || n != q || ref_mul(n, base) + rem != a) ++bad;
	}
	pr_info("x68k-math selftest: %u errors in %u cases\n", bad, i + 4 * (u32)ARRAY_SIZE(bases));
	return 0;
}
late_initcall(x68k_math_selftest);
#endif
