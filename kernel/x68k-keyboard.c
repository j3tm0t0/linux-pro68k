// SPDX-License-Identifier: GPL-2.0
/* X68000 keyboard, MFP USART 2400 baud, bit 7 marks key release. */
#include <linux/init.h>
#include <linux/input.h>
#include <linux/interrupt.h>
#include <linux/bitmap.h>
#include <linux/console.h>
#include <linux/vt_kern.h>
#include <linux/kbd_kern.h>
#define MFP(n) (*(volatile u8 *)(0xe88001+2*(n)))
extern void x68k_font_step(int step);
static struct input_dev *kbd;
static DECLARE_BITMAP(held,128);
static DECLARE_BITMAP(consumed,128);
static const unsigned short keys[128] = {
 [0x01]=KEY_ESC,[0x02]=KEY_1,[0x03]=KEY_2,[0x04]=KEY_3,[0x05]=KEY_4,
 [0x06]=KEY_5,[0x07]=KEY_6,[0x08]=KEY_7,[0x09]=KEY_8,[0x0a]=KEY_9,
 [0x0b]=KEY_0,[0x0c]=KEY_MINUS,[0x0d]=KEY_EQUAL,[0x0e]=KEY_YEN,
 [0x0f]=KEY_BACKSPACE,[0x10]=KEY_TAB,[0x11]=KEY_Q,[0x12]=KEY_W,
 [0x13]=KEY_E,[0x14]=KEY_R,[0x15]=KEY_T,[0x16]=KEY_Y,[0x17]=KEY_U,
 [0x18]=KEY_I,[0x19]=KEY_O,[0x1a]=KEY_P,[0x1b]=KEY_LEFTBRACE,
 [0x1c]=KEY_RIGHTBRACE,[0x1d]=KEY_ENTER,[0x1e]=KEY_A,[0x1f]=KEY_S,
 [0x20]=KEY_D,[0x21]=KEY_F,[0x22]=KEY_G,[0x23]=KEY_H,[0x24]=KEY_J,
 [0x25]=KEY_K,[0x26]=KEY_L,[0x27]=KEY_SEMICOLON,[0x28]=KEY_APOSTROPHE,
 [0x29]=KEY_BACKSLASH,[0x2a]=KEY_Z,[0x2b]=KEY_X,[0x2c]=KEY_C,
 [0x2d]=KEY_V,[0x2e]=KEY_B,[0x2f]=KEY_N,[0x30]=KEY_M,
 [0x31]=KEY_COMMA,[0x32]=KEY_DOT,[0x33]=KEY_SLASH,[0x34]=KEY_RO,
 [0x35]=KEY_SPACE,[0x36]=KEY_HOME,[0x37]=KEY_DELETE,
 [0x38]=KEY_PAGEUP,[0x39]=KEY_PAGEDOWN,[0x3a]=KEY_UNDO,
 [0x3b]=KEY_LEFT,[0x3c]=KEY_UP,[0x3d]=KEY_RIGHT,[0x3e]=KEY_DOWN,
 [0x3f]=KEY_CLEAR,[0x40]=KEY_KPSLASH,[0x41]=KEY_KPASTERISK,
 [0x42]=KEY_KPMINUS,[0x43]=KEY_KP7,[0x44]=KEY_KP8,[0x45]=KEY_KP9,
 [0x46]=KEY_KPPLUS,[0x47]=KEY_KP4,[0x48]=KEY_KP5,[0x49]=KEY_KP6,
 [0x4a]=KEY_KPEQUAL,[0x4b]=KEY_KP1,[0x4c]=KEY_KP2,[0x4d]=KEY_KP3,
 [0x4e]=KEY_KPENTER,[0x4f]=KEY_KP0,[0x50]=KEY_KPCOMMA,[0x51]=KEY_KPDOT,
 [0x54]=KEY_HELP,[0x55]=KEY_F11,[0x56]=KEY_F12,[0x5a]=KEY_KATAKANA,
 [0x5d]=KEY_CAPSLOCK,[0x5e]=KEY_INSERT,[0x5f]=KEY_HIRAGANA,
 [0x60]=KEY_ZENKAKUHANKAKU,[0x61]=KEY_PAUSE,[0x62]=KEY_COPY,
 [0x63]=KEY_F1,[0x64]=KEY_F2,[0x65]=KEY_F3,[0x66]=KEY_F4,[0x67]=KEY_F5,
 [0x68]=KEY_F6,[0x69]=KEY_F7,[0x6a]=KEY_F8,[0x6b]=KEY_F9,[0x6c]=KEY_F10,
 [0x70]=KEY_LEFTSHIFT,[0x71]=KEY_LEFTCTRL,[0x73]=KEY_LEFTALT,[0x74]=KEY_NUMLOCK,
};
static void receive(u8 code)
{
 unsigned int scan=code&0x7f;
 bool down=!(code&0x80), repeat=test_bit(scan,held);
 int step=0;
 if (down) set_bit(scan,held); else clear_bit(scan,held);
 if (scan==0x72) return; /* Opt.1 reserved as console font modifier. */
 if (!down && test_and_clear_bit(scan,consumed)) return;
 if (down && test_bit(scan,consumed)) return;
 if (down && !repeat && test_bit(0x72,held)) {
  if (scan>=0x63 && scan<=0x65) {
   set_bit(scan,consumed); set_console(scan-0x63); return;
  }
  if (scan==0x46 || (scan==0x27 && test_bit(0x70,held))) step=1;
  if (scan==0x42 || scan==0x0c) step=-1;
  if (step) { set_bit(scan,consumed); x68k_font_step(step); return; }
 }
 if (keys[scan]) { input_event(kbd, EV_KEY, keys[scan], down && repeat ? 2 : down); input_sync(kbd); }
}
static irqreturn_t keyboard_rx(int irq, void *unused)
{
 int n=32;
 while ((MFP(21)&0x80) && n--) receive(MFP(23));
 return IRQ_HANDLED;
}
static int __init keyboard_init(void)
{
 int i,ret;
 kbd=input_allocate_device();
 if (!kbd) return -ENOMEM;
 kbd->name="X68000 standard keyboard"; kbd->phys="x68k-mfp/input0";
 kbd->id.bustype=BUS_HOST;
 for (i=0;i<ARRAY_SIZE(keys);i++) if (keys[i]) input_set_capability(kbd,EV_KEY,keys[i]);
 /* The keyboard generates repeated make codes; do not add software repeat. */
 ret=input_register_device(kbd);
 if (ret) { input_free_device(kbd); return ret; }
 /* Timer B supplies the keyboard USART clock: 4 MHz / 4 / 13 / 2 / 16. */
 *(volatile u8 *)0xe8e007=8; /* keyboard enable, HRL=0 */
 MFP(3)&=~0x11; MFP(13)=0x10; MFP(16)=13; MFP(13)=1;
 MFP(20)=0x88; MFP(21)=1; MFP(22)=1;
 /* Drain keys left by Human68k before enabling receive interrupts. */
 for (i=0;i<32 && (MFP(21)&0x80);i++) (void)MFP(23);
 console_lock();
 for (i=0;i<3;i++) {
  ret=vc_allocate(i);
  if (ret) break;
 }
 console_unlock();
 if (ret) { input_unregister_device(kbd); return ret; }
 ret=request_irq(7,keyboard_rx,0,"x68k-keyboard",NULL);
 if (ret) { input_unregister_device(kbd); return ret; }
 MFP(3)|=0x10; MFP(9)|=0x10;
 pr_info("X68000 keyboard ready, Opt.1 + keypad +/- changes font, F1-F3 switches VT\n");
 return 0;
}
device_initcall(keyboard_init);
