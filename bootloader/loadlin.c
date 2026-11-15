/* SPDX-License-Identifier: GPL-2.0 */
#include <x68k/dos.h>
#include <x68k/iocs.h>
#include <stdint.h>
#include <string.h>
/* Fixed target is RAM-only MC68000 / 12 MiB, linked kernel at 1 MiB. */
extern unsigned char handover_start[], handover_end[];
static void say(const char *s) { _iocs_b_print(s); }
static volatile unsigned char *const scc=(void *)0xe98005;
static void scc_delay(void) { __asm__ volatile("nop; nop; nop; nop; nop; nop; nop; nop" ::: "memory"); }
static void scc_wr(unsigned char r,unsigned char v) { *scc=r;scc_delay();*scc=v;scc_delay(); }
static void serial_message(const char *s)
{
 long old=_dos_super(0);
 while(*s){while(!(*scc&4));*(volatile unsigned char *)0xe98007=*s++;scc_delay();}
 if(old>0)_dos_super(old);
}
static void serial_init(void)
{
 long old=_dos_super(0);unsigned short sr;
 __asm__ volatile("move.w %%sr,%0; ori.w #0x700,%%sr":"=d"(sr)::"memory");
 scc_wr(9,0x80);scc_wr(4,0x44);scc_wr(1,0);scc_wr(3,0xc0);scc_wr(5,0x60);
 scc_wr(10,0);scc_wr(11,0x50);scc_wr(12,0);scc_wr(13,0);scc_wr(14,3);scc_wr(3,0xc1);scc_wr(5,0xea);scc_wr(9,0);
 __asm__ volatile("move.w %0,%%sr"::"d"(sr):"memory");
 if(old>0)_dos_super(old);
}
static int append(const char *path,unsigned char *p,long cap)
{
 int fd=_dos_open(path,0);long n,total=0;
 if(fd<0) {say("Cannot open ");say(path);say("\r\n");return -1;}
 while((n=_dos_read(fd,(char *)p+total,cap-total))>0){total+=n;if(total==cap){_dos_close(fd);return -1;}}
 _dos_close(fd); return n<0 ? -1 : total;
}
int loader_main(const unsigned char *cmd)
{
 char names[2][128];int count=0;unsigned int j;
 long total=0,n;unsigned char *buffer;
 unsigned int pos=1;
 say("LOADLIN.X - X68000 Linux/noMMU loader\r\n");
 while(pos<=cmd[0] && count<2){
  while(pos<=cmd[0] && cmd[pos]==' ')++pos;
  if(pos>cmd[0])break;
  j=0;while(pos<=cmd[0] && cmd[pos]!=' ' && j<127)names[count][j++]=cmd[pos++];
  names[count++][j]=0;
 }
 if(!count){say("Usage: LOADLIN LINUX.BIN\r\n       LOADLIN A:LINUX.001 B:LINUX.002\r\n");return 1;}
 serial_init(); serial_message("LOADLIN START 78125 8N1\r\n");
 buffer=_dos_malloc(0x700000);
 if((intptr_t)buffer<0){say("Need 7 MiB of free DOS memory (12 MiB machine).\r\n");return 1;}
 for(int i=0;i<count;++i){say("Reading ");say(names[i]);say("\r\n");
  serial_message("LOADLIN READ ");serial_message(names[i]);serial_message("\r\n");
  n=append(names[i],buffer+total,0x700000-total);
  if(n<=0){say("Image read failed / too large\r\n");_dos_mfree(buffer);return 1;}total+=n;
 }
 if(total<64 || buffer[0]!=0x46 || buffer[1]!=0xfc){say("Invalid raw kernel image\r\n");_dos_mfree(buffer);return 1;}
 say("Entering Linux. Serial: 78125 8N1, no flow control.\r\n");
 serial_message("LOADLIN ENTER LINUX\r\n");
 _dos_super(0);
 /* The 0x8000 stub is below kernel and DOS allocations, with IRQs masked
    before it overwrites any DOS state. It is consumed immediately. */
 __asm__ volatile("move.w #0x2700,%%sr" ::: "memory");
 memcpy((void *)0x8000,handover_start,handover_end-handover_start);
 __asm__ volatile("move.l %0,%%a0; move.l %1,%%d0; jmp 0x8000" :: "a"(buffer),"d"(total):"a0","d0","memory");
 __builtin_unreachable();
}
