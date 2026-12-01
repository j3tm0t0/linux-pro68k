// SPDX-License-Identifier: GPL-2.0
/*
 * Frame buffers for the X680x0 MMU kernel: the built-in graphic VRAM, and a
 * TS-6BGA graphics board (Cirrus Logic GD5434) when one answers.
 *
 * Both give user space RGB565 in ordinary memory. Deferred I/O and the
 * drawing hooks copy the touched lines to the board:
 *
 * - Graphic VRAM (fb "x68k-gvram"): 512x512 in the 65536 colour mode at
 *   31 kHz (CRTC values from Inside X68000, PDF p.236). A pixel there is
 *   G5 R5 B5 I1, which no standard 16-bit layout matches, so each line is
 *   converted. x68k_fb=0 leaves the screen alone.
 *
 * - TS-6BGA (fb "x68k-ts6bga"): 1024x768 RGB565 in its 2 MiB VRAM, seen by the
 *   CPU through a 64 KiB window at $EE0000 (x68k_ts6bga=2: $EF0000) with
 *   16 KiB banks (GR09, GR0B bit 5). The VGA ports at $E9E3xx have the two
 *   bytes of each pair swapped, and a 16-bit word in the window is the pixel
 *   in m68k order. Only the registers that select the depth, size, pitch and
 *   start are written: this was written against the TS-6BGA model in pix68k
 *   (src/x68k/ts6bga.cpp), not a real board, whose CRTC timing and pixel
 *   clock are left as the board's driver set them. x68k_ts6bga=0 skips it.
 *
 * Each fb hangs off a platform device: Xorg's fbdevhw only accepts a frame
 * buffer with /sys/class/graphics/fbN/device/subsystem.
 */
#include <linux/fb.h>
#include <linux/init.h>
#include <linux/io.h>
#include <linux/kernel.h>
#include <linux/mm.h>
#include <linux/platform_device.h>
#include <linux/spinlock.h>
#include <linux/vmalloc.h>
#include <asm/hwtest.h>

struct x68kfb;
struct x68kfb_board {
	const char *name;
	unsigned int w, h;
	/* map: ioremap and probe, without changing what is shown */
	int (*map)(struct x68kfb *par);
	void (*unmap)(struct x68kfb *par);
	/* start: set the mode and show the board, once the fb is registered */
	void (*start)(struct x68kfb *par);
	void (*flush)(struct x68kfb *par, const u16 *src, unsigned int y0, unsigned int y1);
};

struct x68kfb {
	unsigned int w, h;
	/* the board tables are __initconst; keep what runs later here */
	void (*flush)(struct x68kfb *par, const u16 *src, unsigned int y0, unsigned int y1);
	volatile u8 __iomem *regs;
	volatile u16 __iomem *vram;
	u32 pseudo_palette[16];
	spinlock_t lock;
	int bank;
};

/* ---- graphic VRAM ---- */

#define CRTC(n) (*(volatile u16 *)(0xe80000UL + 2 * (n)))
#define VC_R0 (*(volatile u16 *)0xe82400UL)
#define VC_R2 (*(volatile u16 *)0xe82600UL)
#define GPAL(i) (*(volatile u16 *)(0xe82000UL + 2 * (i)))

static int gvram_enable = 1;

static void gvram_flush(struct x68kfb *par, const u16 *s, unsigned int y0, unsigned int y1)
{
	volatile u16 __iomem *d = par->vram + y0 * 512;
	unsigned int n;
	u16 v;

	for (n = (y1 - y0) * par->w; n; --n) {
		v = *s++;
		/* RGB565 -> G5 R5 B5 I1: drop the low green bit, I = 0 */
		*d++ = ((v << 5) & 0xf800) | ((v >> 5) & 0x07c0) | ((v << 1) & 0x003e);
	}
}

static int __init gvram_map(struct x68kfb *par)
{
	par->vram = ioremap(0xc00000, 512 * 512 * 2);
	return par->vram ? 0 : -ENOMEM;
}

static void __init gvram_unmap(struct x68kfb *par)
{
	iounmap((void __iomem *)par->vram);
}

static void __init gvram_start(struct x68kfb *par)
{
	static const u16 crtc512[9] = { 0x5b, 0x09, 0x11, 0x51, 0x237, 0x05, 0x28, 0x228, 0x1b };
	unsigned int i;

	/* From a higher mode (768x512) to a lower one: R20 first, R00 last
	 * (Inside X68000, PDF p.241). R20 0x0315: 65536 colours, 512x512
	 * real screen, 31 kHz, 512 lines, 512 dots. */
	CRTC(20) = 0x0315;
	for (i = 1; i < 9; ++i)
		CRTC(i) = crtc512[i];
	CRTC(0) = crtc512[0];
	for (i = 12; i < 20; ++i)
		CRTC(i) = 0;		/* graphic scroll */
	VC_R0 = 3;			/* same as R20 bits 8-10 */
	/* 65536 colours: identity palettes, as set at screen initialisation */
	for (i = 0; i < 256; i += 2)
		GPAL(i) = GPAL(i + 1) = (i << 8) | (i + 1);
	for (i = 0; i < 512 * 512; ++i)
		par->vram[i] = 0;
	VC_R2 = 0x000f;			/* graphic pages on, text off */
}

/* ---- TS-6BGA ---- */

static int ts6bga_window = 1;

#define TS_STRIDE 2048
static void ts_out(struct x68kfb *par, unsigned int index_port, u8 index, u8 value)
{
	/* index at the odd byte of the pair, data at the even one */
	par->regs[index_port] = index;
	par->regs[index_port - 1] = value;
}
#define TS_SR(p, i, v) ts_out(p, 0x3c5, i, v)
#define TS_GR(p, i, v) ts_out(p, 0x3cf, i, v)
#define TS_CR(p, i, v) ts_out(p, 0x3d5, i, v)
static u8 ts_in(struct x68kfb *par, unsigned int index_port, u8 index)
{
	par->regs[index_port] = index;
	return par->regs[index_port - 1];
}

static void ts6bga_flush(struct x68kfb *par, const u16 *s, unsigned int y0, unsigned int y1)
{
	unsigned long flags;
	unsigned int y, x;

	for (y = y0; y < y1; ++y, s += par->w) {
		unsigned long off = (unsigned long)y * TS_STRIDE;
		volatile u16 __iomem *d = par->vram + (off & 0x3fff) / 2;

		/* A 2048-byte line never crosses a 16 KiB bank. */
		spin_lock_irqsave(&par->lock, flags);
		if (par->bank != off >> 14) {
			par->bank = off >> 14;
			TS_GR(par, 0x09, par->bank);
		}
		for (x = 0; x < par->w; ++x)
			d[x] = s[x];
		spin_unlock_irqrestore(&par->lock, flags);
	}
}

static int __init ts6bga_map(struct x68kfb *par)
{
	par->regs = ioremap(0xe9e000, 0x400);
	if (!par->regs)
		return -ENOMEM;
	if (!hwreg_present(par->regs + 0x3c5)) {
		iounmap((void __iomem *)par->regs);
		return -ENODEV;
	}
	par->vram = ioremap(ts6bga_window == 2 ? 0xef0000 : 0xee0000, 0x10000);
	if (!par->vram) {
		iounmap((void __iomem *)par->regs);
		return -ENOMEM;
	}
	return 0;
}

static void __init ts6bga_unmap(struct x68kfb *par)
{
	iounmap((void __iomem *)par->vram);
	iounmap((void __iomem *)par->regs);
}

static void __init ts6bga_start(struct x68kfb *par)
{
	unsigned int i, b;
	u8 v;

	TS_SR(par, 0x07, 0x07);		/* extended, 16 bits per pixel */
	for (i = 0; i < 4; ++i)		/* the 5th access reaches the hidden DAC */
		(void)par->regs[0x3c7];
	par->regs[0x3c7] = 0xc1;	/* 5-6-5 */
	TS_GR(par, 0x0b, 0x20);		/* 16 KiB banks */
	TS_CR(par, 0x01, 1024 / 8 - 1);
	TS_CR(par, 0x12, (768 - 1) & 0xff);
	/* CR07 also holds overflow bits of the vertical timing: change only
	 * bits 1 and 6, the display end bits 8 and 9 (767 = 0x2ff). */
	v = ts_in(par, 0x3d5, 0x07) & ~0x42;
	TS_CR(par, 0x07, v | ((767 >> 8) & 1) << 1 | ((767 >> 9) & 1) << 6);
	TS_CR(par, 0x13, (TS_STRIDE / 8) & 0xff);
	/* CR1B: pitch bit 8 (bit 4); start address bits 16-18 (bits 0, 2, 3) */
	v = ts_in(par, 0x3d5, 0x1b) & ~0x1d;
	TS_CR(par, 0x1b, v | ((TS_STRIDE / 8) >> 8) << 4);
	TS_CR(par, 0x0c, 0);
	TS_CR(par, 0x0d, 0);
	TS_CR(par, 0x1d, ts_in(par, 0x3d5, 0x1d) & ~0x80);	/* start address bit 19 */
	for (b = 0; b < 2 * 1024 * 1024 / 0x4000; ++b) {
		TS_GR(par, 0x09, b);
		for (i = 0; i < 0x2000; ++i)
			par->vram[i] = 0;
	}
	par->bank = b - 1;
	par->regs[0x211] |= 0x40;	/* show the board's screen */
}

/* ---- common ---- */

static void x68kfb_lines(struct fb_info *info, unsigned int y0, unsigned int y1)
{
	struct x68kfb *par = info->par;

	if (y1 > par->h)
		y1 = par->h;
	if (y0 < y1)
		par->flush(par, (const u16 *)info->screen_buffer + y0 * par->w, y0, y1);
}

static void x68kfb_deferred_io(struct fb_info *info, struct list_head *pagereflist)
{
	struct fb_deferred_io_pageref *ref;
	unsigned int line = info->fix.line_length;

	list_for_each_entry(ref, pagereflist, list) {
		unsigned long o = ref->offset;

		x68kfb_lines(info, o / line, (o + PAGE_SIZE + line - 1) / line);
	}
}

static void x68kfb_damage_range(struct fb_info *info, off_t off, size_t len)
{
	unsigned int line = info->fix.line_length;

	x68kfb_lines(info, off / line, (off + len + line - 1) / line);
}

static void x68kfb_damage_area(struct fb_info *info, u32 x, u32 y, u32 w, u32 h)
{
	x68kfb_lines(info, y, y + h);
}

FB_GEN_DEFAULT_DEFERRED_SYSMEM_OPS(x68kfb, x68kfb_damage_range, x68kfb_damage_area)

static int x68kfb_setcolreg(unsigned int regno, unsigned int red, unsigned int green,
			    unsigned int blue, unsigned int transp, struct fb_info *info)
{
	struct x68kfb *par = info->par;

	if (regno >= ARRAY_SIZE(par->pseudo_palette))
		return -EINVAL;
	par->pseudo_palette[regno] = (red & 0xf800) | ((green & 0xfc00) >> 5) | (blue >> 11);
	return 0;
}

static const struct fb_ops x68kfb_ops = {
	.owner = THIS_MODULE,
	FB_DEFAULT_DEFERRED_OPS(x68kfb),
	.fb_setcolreg = x68kfb_setcolreg,
};

static int __init x68kfb_add(const struct x68kfb_board *board)
{
	unsigned int w = board->w, h = board->h;
	struct platform_device *pdev;
	struct fb_deferred_io *defio;
	struct fb_info *info;
	struct x68kfb *par;
	bool mapped = false;
	void *mem;
	int ret;

	pdev = platform_device_register_simple(board->name, -1, NULL, 0);
	if (IS_ERR(pdev))
		return PTR_ERR(pdev);
	ret = -ENOMEM;
	mem = vzalloc(w * h * 2);
	defio = kzalloc(sizeof(*defio), GFP_KERNEL);
	info = framebuffer_alloc(sizeof(*par), &pdev->dev);
	if (!mem || !defio || !info)
		goto fail;
	par = info->par;
	par->flush = board->flush;
	par->w = w;
	par->h = h;
	spin_lock_init(&par->lock);
	ret = board->map(par);
	if (ret)
		goto fail;
	mapped = true;
	strscpy(info->fix.id, board->name, sizeof(info->fix.id));
	info->fix.type = FB_TYPE_PACKED_PIXELS;
	info->fix.visual = FB_VISUAL_TRUECOLOR;
	info->fix.line_length = w * 2;
	info->fix.smem_len = w * h * 2;
	info->fix.accel = FB_ACCEL_NONE;
	info->var.xres = info->var.xres_virtual = w;
	info->var.yres = info->var.yres_virtual = h;
	info->var.bits_per_pixel = 16;
	info->var.red = (struct fb_bitfield){ 11, 5, 0 };
	info->var.green = (struct fb_bitfield){ 5, 6, 0 };
	info->var.blue = (struct fb_bitfield){ 0, 5, 0 };
	info->var.activate = FB_ACTIVATE_NOW;
	info->var.height = info->var.width = -1;
	info->var.vmode = FB_VMODE_NONINTERLACED;
	info->screen_buffer = mem;
	info->pseudo_palette = par->pseudo_palette;
	info->fbops = &x68kfb_ops;
	info->flags = FBINFO_VIRTFB;
	defio->delay = HZ / 20;
	defio->deferred_io = x68kfb_deferred_io;
	info->fbdefio = defio;
	ret = fb_deferred_io_init(info);
	if (ret)
		goto fail;
	ret = register_framebuffer(info);
	if (ret) {
		fb_deferred_io_cleanup(info);
		goto fail;
	}
	/* Only now change what the screen shows; nothing can fail after this.
	 * The init call runs before user space can open the fb. */
	board->start(par);
	fb_info(info, "%s %ux%u RGB565 (shadow in RAM)\n", board->name, w, h);
	return 0;
fail:
	if (mapped)
		board->unmap(par);
	if (info)
		framebuffer_release(info);
	kfree(defio);
	vfree(mem);
	platform_device_unregister(pdev);
	return ret;
}

static const struct x68kfb_board gvram_board __initconst = {
	.name = "x68k-gvram", .w = 512, .h = 512,
	.map = gvram_map, .unmap = gvram_unmap, .start = gvram_start, .flush = gvram_flush,
};

static const struct x68kfb_board ts6bga_board __initconst = {
	.name = "x68k-ts6bga", .w = 1024, .h = 768,
	.map = ts6bga_map, .unmap = ts6bga_unmap, .start = ts6bga_start, .flush = ts6bga_flush,
};

static int __init x68kfb_init(void)
{
	int ret;

	if (gvram_enable) {
		ret = x68kfb_add(&gvram_board);
		if (ret)
			pr_err("x68k-gvram: not registered (%d)\n", ret);
	}
	if (ts6bga_window) {
		ret = x68kfb_add(&ts6bga_board);
		if (ret == -ENODEV)
			pr_info("x68k-ts6bga: no board\n");
		else if (ret)
			pr_err("x68k-ts6bga: not registered (%d)\n", ret);
	}
	return 0;
}
device_initcall(x68kfb_init);

static int __init x68kfb_setup(char *v)
{
	gvram_enable = !v || v[0] != '0';
	return 0;
}
early_param("x68k_fb", x68kfb_setup);

static int __init ts6bga_setup(char *v)
{
	ts6bga_window = v && v[0] == '0' ? 0 : v && v[0] == '2' ? 2 : 1;
	return 0;
}
early_param("x68k_ts6bga", ts6bga_setup);
