/* Minimal reproducer for m68k GCC 14.2 odd WORD/LONG builtin-copy accesses.
 * Compile with -m68000 -mstrict-align -Os -fno-store-merging -ffreestanding.
 * BYTE_COPY reproduces the BSP's CONFIG_X68000-only workaround.
 */
typedef unsigned short u16;
typedef unsigned long u32;
typedef unsigned long long u64;
#ifdef BYTE_COPY
static inline void copy(void *dst,const void *src,unsigned int n)
{
 volatile unsigned char *d=dst;
 const volatile unsigned char *s=src;
 while (n--) *d++=*s++;
}
#elif defined(ARCH_ROUTINE)
extern void *memcpy(void *,const void *,unsigned int);
extern void *memset(void *,int,unsigned int);
#define copy memcpy
#else
#define copy __builtin_memcpy
#endif
void store16(void *p,u16 v) { copy(p,&v,sizeof(v)); }
void store32(void *p,u32 v) { copy(p,&v,sizeof(v)); }
void store64(void *p,u64 v) { copy(p,&v,sizeof(v)); }
u16 load16(const void *p) { u16 v;copy(&v,p,sizeof(v));return v; }
u32 load32(const void *p) { u32 v;copy(&v,p,sizeof(v));return v; }
u64 load64(const void *p) { u64 v;copy(&v,p,sizeof(v));return v; }
void inquiry_cdb(void (*consume)(unsigned char *),unsigned char length)
{
 unsigned char cmd[16];
#ifdef BYTE_COPY
 volatile unsigned char *p=cmd;
 unsigned int n=sizeof(cmd);
 while (n--) *p++=0;
#elif defined(ARCH_ROUTINE)
 memset(cmd,0,6);
#else
 __builtin_memset(cmd,0,6);
#endif
 cmd[0]=0x12;cmd[4]=length;consume(cmd);
}

void copy_parent(char *p) { copy(p,"../",4); }
