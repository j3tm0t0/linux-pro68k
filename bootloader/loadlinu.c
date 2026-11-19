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
static void report(const char *s) { say(s);serial_message(s); }
static void number(long value)
{
 char s[11]="0x00000000";unsigned long v=(unsigned long)value;
 for(int i=9;i>=2;--i){s[i]="0123456789abcdef"[v&15];v>>=4;}
 report(s);
}
static int failure(const char *code,const char *message,const char *path,long dos)
{
 report("LOADLINU ERROR ");report(code);report(": ");report(message);
 if(path){report(" ");report(path);}
 if(dos<0){report(" (DOS=");number(dos);report(")");}
 report("\r\nLinux has not been entered; returning to Human68k.\r\n"
        "Check files, media and free RAM, then run LOADLINU again.\r\n"
        "If DOS does not respond, reset and boot the Human68k disk.\r\n");
 return 1;
}
static int append(const char *path,unsigned char *p,long cap)
{
 int fd=_dos_open(path,0);long n,total=0;
 if(fd<0){failure("E_OPEN","cannot open",path,fd);return -1;}
 while((n=_dos_read(fd,(char *)p+total,cap-total))>0){
  total+=n;
  if(total==cap){_dos_close(fd);failure("E_SIZE","combined image must be smaller than 7 MiB",path,0);return -1;}
 }
 _dos_close(fd);
 if(n<0){failure("E_READ","read failed",path,n);return -1;}
 if(!total){failure("E_EMPTY","empty image part",path,0);return -1;}
 return total;
}
int loader_main(const unsigned char *cmd)
{
 char names[2][128];int count=0;unsigned int j;
 long total=0,n;unsigned char *buffer;
 unsigned int pos=1;
 serial_init();serial_message("LOADLINU START 78125 8N1\r\n");
 report("LOADLINU.X - X68000 Linux/noMMU loader\r\n");
 while(pos<=cmd[0]){
  while(pos<=cmd[0] && cmd[pos]==' ')++pos;
  if(pos>cmd[0])break;
  if(count==2)return failure("E_ARGS","expected one or two filenames",0,0);
  j=0;while(pos<=cmd[0] && cmd[pos]!=' ' && j<127)names[count][j++]=cmd[pos++];
  if(pos<=cmd[0] && cmd[pos]!=' ')return failure("E_ARGS","filename exceeds 127 bytes",0,0);
  names[count++][j]=0;
 }
 if(!count){report("Usage: LOADLINU LINUX.BIN\r\n       LOADLINU A:LINUX.001 B:LINUX.002\r\n");return failure("E_ARGS","no image filename",0,0);}
 buffer=_dos_malloc(0x700000);
 if((intptr_t)buffer<0)return failure("E_MEMORY","need 7 MiB contiguous free DOS RAM (12 MiB target)",0,(long)buffer);
 for(int i=0;i<count;++i){report("LOADLINU READ ");report(names[i]);report("\r\n");
  n=append(names[i],buffer+total,0x700000-total);
  if(n<0){_dos_mfree(buffer);return 1;}total+=n;
 }
 if(total<64 || buffer[0]!=0x46 || buffer[1]!=0xfc){_dos_mfree(buffer);return failure("E_IMAGE","expected raw 68000 kernel (>=64 bytes, entry 46fc); ELF/gzip are not supported",0,0);}
 say("Entering Linux. Serial: 78125 8N1, no flow control.\r\n");
 serial_message("LOADLINU ENTER LINUX\r\n");
 _dos_super(0);
 /* The 0x8000 stub is below kernel and DOS allocations, with IRQs masked
    before it overwrites any DOS state. It is consumed immediately. */
 __asm__ volatile("move.w #0x2700,%%sr" ::: "memory");
 memcpy((void *)0x8000,handover_start,handover_end-handover_start);
 __asm__ volatile("move.l %0,%%a0; move.l %1,%%d0; jmp 0x8000" :: "a"(buffer),"d"(total):"a0","d0","memory");
 __builtin_unreachable();
}
