// SPDX-License-Identifier: GPL-2.0
/* X68000 text VRAM: first of four 1-bit 1024x1024 planes. */
#include <linux/init.h>
#include <linux/fb.h>
#include <linux/console.h>
#include <linux/vt_kern.h>
#include <linux/workqueue.h>
#include <linux/module.h>
#include <linux/io.h>
#define W(a) (*(volatile u16 *)(a))
#define B(a) (*(volatile u8 *)(a))
#define CRTC(r) W(0xe80000 + 2*(r))
static unsigned int mode = 19;
static int __init video_mode(char *s)
{
 unsigned int n;
 if (kstrtouint(s, 0, &n) || (n != 16 && n != 18 && n != 19)) return 0;
 mode = n; return 1;
}
__setup("x68k_video=", video_mode);
static const u16 timing[][9] = {
 {0x89,0x0e,0x1c,0x7c,0x237,5,0x28,0x228,0x16}, /* 768x512 */
 {0xaf,0x0f,0x1f,0x9f,0x1d0,7,0x20,0x1c8,0x1a}, /* 1024x848 interlace */
 {0x63,0x0b,0x0d,0x5d,0x20c,1,0x21,0x201,0x17}, /* VGA 640x480 */
};
static int setcolreg(unsigned int reg, unsigned int r, unsigned int g,
 unsigned int b, unsigned int trans, struct fb_info *info)
{
 if (reg > 1) return 1;
 W(0xe82200 + reg*2) = ((g>>11)<<11) | ((r>>11)<<6) | ((b>>11)<<1);
 return 0;
}
extern void x68k_blit_rows(void *dst, const void *src, unsigned int bytes,
 unsigned int height, unsigned int invert);
static void x68k_imageblit(struct fb_info *info, const struct fb_image *image)
{
 if (image->depth != 1 || (image->dx & 7) || (image->width & 7) ||
     !image->width || !image->height || image->fg_color > 1 ||
     image->bg_color > 1 || image->fg_color == image->bg_color ||
     image->dx + image->width > 1024 || image->dy + image->height > 1024) {
  cfb_imageblit(info,image); return;
 }
 x68k_blit_rows((void *)(0xe00000 + image->dy*128 + image->dx/8),
  image->data, image->width/8, image->height,
  image->fg_color ? 0 : ~0U);
}
static int x68k_pan(struct fb_var_screeninfo *var, struct fb_info *info)
{
 if (var->xoffset || var->yoffset >= 1024) return -EINVAL;
 CRTC(11) = var->yoffset;
 return 0;
}
/* A complete high->low HSYNC transition marks completion of the preceding
 * front-porch copy. Bound polling so broken sync cannot hang the kernel. */
static int raster_sync(void)
{
 int count=65535;
 while ((s8)B(0xe88001)>=0) if (!--count) return -ETIMEDOUT;
 count=65535;
 while ((s8)B(0xe88001)<0) if (!--count) return -ETIMEDOUT;
 return 0;
}
static void x68k_copyarea(struct fb_info *info, const struct fb_copyarea *a)
{
 unsigned long flags;
 int src, dst, n, step=1, ret=0;
 u16 saved;
 /* Raster copy operates on a full 1024-pixel by four-line block. The
  * invisible right margin is exclusively ours, so copying it is harmless. */
 if (a->sx || a->dx || a->width != info->var.xres ||
     ((a->sy | a->dy | a->height)&3) || !a->height ||
     a->sy+a->height>1024 || a->dy+a->height>1024) {
  cfb_copyarea(info,a); return;
 }
 src=a->sy/4; dst=a->dy/4; n=a->height/4;
 if (dst>src) { src+=n-1; dst+=n-1; step=-1; }
 saved=CRTC(21);
 local_irq_save(flags);
 ret=raster_sync();
 if (ret) { local_irq_restore(flags); cfb_copyarea(info,a); return; }
 CRTC(21)=1;
 while (n--) {
  CRTC(22)=(src<<8)|dst;
  W(0xe80480)=8;
  /* Let the scheduled copy finish before changing source/destination. */
  ret=raster_sync();
  if (ret) break;
  W(0xe80480)=0;
  local_irq_restore(flags);
  src+=step; dst+=step;
  local_irq_save(flags);
 }
 W(0xe80480)=0; CRTC(21)=saved;
 local_irq_restore(flags);
 if (ret) pr_warn_ratelimited("X68000 raster-copy sync timeout\n");
}
static const struct fb_ops ops = {
 .owner = THIS_MODULE,
 __FB_DEFAULT_IOMEM_OPS_RDWR,
 __FB_DEFAULT_IOMEM_OPS_MMAP,
 .fb_fillrect = cfb_fillrect,
 .fb_copyarea = x68k_copyarea,
 .fb_imageblit = x68k_imageblit,
 .fb_pan_display = x68k_pan,
 .fb_setcolreg = setcolreg,
};
static const char * const fonts[] = {"VGA8x8", "VGA8x16", "TER16x32"};
static atomic_t font_steps = ATOMIC_INIT(0);
static void font_work_fn(struct work_struct *work)
{
 struct console_font font = {};
 struct vc_data *vc;
 int next, ret, font_index = 1, steps = atomic_xchg(&font_steps, 0);
 console_lock();
 vc = vc_cons[fg_console].d;
 if (vc) {
  if (vc->vc_font.height == 8) font_index = 0;
  else if (vc->vc_font.height == 32) font_index = 2;
 }
 next = clamp(font_index + steps, 0, (int)ARRAY_SIZE(fonts)-1);
 if (vc && vc->vc_sw->con_font_default && next != font_index) {
  ret = vc->vc_sw->con_font_default(vc, &font, fonts[next]);
  if (ret) pr_warn("X68000 font change failed: %d\n", ret);
 }
 console_unlock();
 if (atomic_read(&font_steps)) schedule_work(work);
}
static DECLARE_WORK(font_work, font_work_fn);
void x68k_font_step(int step);
void x68k_font_step(int step)
{
 atomic_add(step, &font_steps);
 schedule_work(&font_work);
}
static int __init x68k_fb_init(void)
{
 struct fb_info *info;
 const u16 *t;
 int i, ret;
 info = framebuffer_alloc(0, NULL);
 if (!info) return -ENOMEM;
 t = timing[mode == 18 ? 1 : mode == 19 ? 2 : 0];
 W(0xe82600) = 0; /* Disable all layers during reprogramming. */
 CRTC(21) = 0; CRTC(23) = 0;
 for (i=0; i<8; i++) CRTC(i) = t[i];
 CRTC(20) = t[8]; CRTC(10) = 0; CRTC(11) = 0;
 B(0xe8e007) &= ~2; /* HRL=0, standard oscillator division. */
 for (i=0; i<0x80000; i+=2) W(0xe00000+i) = 0;
 W(0xe82200) = 0; W(0xe82202) = 0xfffe;
 W(0xe82500) = 0; W(0xe82600) = 0x20; /* text only */
 B(0xe8e001) = 15;
 info->screen_base = (char __iomem *)0xe00000;
 info->screen_size = 0x20000;
 info->fix = (struct fb_fix_screeninfo) {
  .id="X68000 text", .smem_start=0xe00000, .smem_len=0x20000,
  .type=FB_TYPE_PACKED_PIXELS, .visual=FB_VISUAL_MONO10,
  .line_length=128, .accel=FB_ACCEL_NONE, .ywrapstep=1,
 };
 info->var = (struct fb_var_screeninfo) {
  .xres=mode==18?1024:mode==19?640:768,
  .yres=mode==18?848:mode==19?480:512,
  .xres_virtual=1024, .yres_virtual=1024, .bits_per_pixel=1,
  .red={0,1,0}, .green={0,1,0}, .blue={0,1,0},
  .vmode=mode==18?FB_VMODE_INTERLACED:FB_VMODE_NONINTERLACED,
 };
 info->fbops = &ops;
 /* Text scroll wraps in the 1024-line plane without copying the screen. */
 info->flags = FBINFO_HWACCEL_YWRAP | FBINFO_HWACCEL_COPYAREA;
 ret = fb_alloc_cmap(&info->cmap, 2, 0);
 if (ret) goto release;
 ret = register_framebuffer(info);
 if (ret) { fb_dealloc_cmap(&info->cmap); goto release; }
 pr_info("X68000 text fb: %ux%u mode %u, stride 128, font keys Opt.1 +/-\n",
  info->var.xres, info->var.yres, mode);
 return 0;
release:
 framebuffer_release(info); return ret;
}
device_initcall(x68k_fb_init);
