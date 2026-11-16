/* SPDX-License-Identifier: GPL-2.0 */
/* m68k time32/time64 diagnostic; run sleep modes in the background. */
#define _GNU_SOURCE
#include <time.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
#include <string.h>
#include <errno.h>
struct k32 { int32_t sec,nsec; };
struct k64 { int64_t sec,nsec; };
static void bytes(const void *p,unsigned n)
{ const unsigned char *s=p;while(n--)printf("%02x",*s++);puts(""); }
static void clocks(void)
{
 for(int id=0;id<=1;id++) {
  struct timespec t={0};struct k32 a={0};struct k64 b={0};int r;
  errno=0;r=clock_gettime(id,&t);printf("LIBC_CLOCK id=%d rc=%d errno=%d sec=%lld nsec=%ld sizeof=%u time_t=%u\n",id,r,errno,(long long)t.tv_sec,t.tv_nsec,(unsigned)sizeof(t),(unsigned)sizeof(time_t));
  errno=0;r=syscall(260,id,&a);printf("RAW32_CLOCK id=%d rc=%d errno=%d sec=%ld nsec=%ld\n",id,r,errno,(long)a.sec,(long)a.nsec);
  errno=0;r=syscall(403,id,&b);printf("RAW64_CLOCK id=%d rc=%d errno=%d sec=%lld nsec=%lld\n",id,r,errno,(long long)b.sec,(long long)b.nsec);
 }
 fflush(stdout);
}
int main(int argc,char **argv)
{
 struct timespec t={.tv_sec=1,.tv_nsec=0};struct k32 a={1,0};struct k64 b={1,0};int r;
 if(argc!=2)return 2;
 printf("PROBE mode=%s sizeof_timespec=%u time_t=%u\n",argv[1],(unsigned)sizeof(t),(unsigned)sizeof(time_t));
 clocks();if(!strcmp(argv[1],"clocks"))return 0;
 printf("REQ_LIBC=");bytes(&t,sizeof(t));printf("REQ32=");bytes(&a,sizeof(a));printf("REQ64=");bytes(&b,sizeof(b));fflush(stdout);
 errno=0;
 if(!strcmp(argv[1],"libc-ns"))r=nanosleep(&t,NULL);
 else if(!strcmp(argv[1],"libc-clock"))r=clock_nanosleep(CLOCK_MONOTONIC,0,&t,NULL);
 else if(!strcmp(argv[1],"raw32"))r=syscall(162,&a,NULL);
 else if(!strcmp(argv[1],"clock32"))r=syscall(262,CLOCK_MONOTONIC,0,&a,NULL);
 else if(!strcmp(argv[1],"raw64"))r=syscall(407,CLOCK_MONOTONIC,0,&b,NULL);
 else return 2;
 printf("PROBE_RETURN mode=%s rc=%d errno=%d\n",argv[1],r,errno);clocks();return r!=0;
}
