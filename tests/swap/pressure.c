/* SPDX-License-Identifier: GPL-2.0 */
/* Bounded anonymous-memory swap proof. No duplicate oracle, sleep or DONTNEED. */
#define _GNU_SOURCE
#include <sys/mman.h>
#include <sys/types.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#define CHUNK (8UL*1024*1024)
#define MAX_CHUNKS 20
#define RESERVE_KB (24UL*1024)
#define MIN_SWAP_KB (8UL*1024)
struct sample { unsigned long available,swapfree,commit,committed,vmswap; unsigned long long out,in; };
static void *areas[MAX_CHUNKS];
static unsigned chunks;
static int old_flags=-1;
static unsigned long value(const char *path,const char *key)
{
 FILE *f=fopen(path,"r");char line[256],name[80];unsigned long x;
 if(!f){perror(path);exit(2);}
 while(fgets(line,sizeof(line),f))if(sscanf(line,"%79s %lu",name,&x)==2 && !strcmp(name,key)){fclose(f);return x;}
 fclose(f);fprintf(stderr,"missing %s in %s\n",key,path);exit(2);
}
static struct sample sample(void)
{
 struct sample s;
 s.available=value("/proc/meminfo","MemAvailable:");s.swapfree=value("/proc/meminfo","SwapFree:");
 s.commit=value("/proc/meminfo","CommitLimit:");s.committed=value("/proc/meminfo","Committed_AS:");
 s.vmswap=value("/proc/self/status","VmSwap:");s.out=value("/proc/vmstat","pswpout");s.in=value("/proc/vmstat","pswpin");return s;
}
static void show(const char *phase,struct sample s)
{
 printf("SWAP_SAMPLE phase=%s pid=%d chunks=%u bytes=%lu MemAvailable_kB=%lu SwapFree_kB=%lu CommitLimit_kB=%lu Committed_AS_kB=%lu VmSwap_kB=%lu pswpout=%llu pswpin=%llu\n",phase,(int)getpid(),chunks,chunks*CHUNK,s.available,s.swapfree,s.commit,s.committed,s.vmswap,s.out,s.in);fflush(stdout);
}
static uint32_t pattern(uint32_t i)
{ uint32_t v=0x6a09e667u^(i*0x9e3779b1u)^(i>>12);return v?v:0xa5a55a5au; }
static int cancelled(void)
{ char input[32];return read(STDIN_FILENO,input,sizeof(input))>0; }
static void cleanup(void)
{
 for(unsigned i=0;i<chunks;i++)munmap(areas[i],CHUNK);
 chunks=0;
 if(old_flags>=0)fcntl(STDIN_FILENO,F_SETFL,old_flags);
 old_flags=-1;
}
static int finish(int rc,const char *reason)
{
 cleanup();
 printf("SWAP_PRESSURE_EXIT rc=%d reason=%s\n",rc,reason);fflush(stdout);return rc;
}
static int one_swapfile(void)
{
 FILE *f=fopen("/proc/swaps","r");char line[512],name[256],type[32];unsigned n=0;int good=0;
 if(!f)return 0;
 if(!fgets(line,sizeof(line),f)){fclose(f);return 0;}
 while(fgets(line,sizeof(line),f)){printf("SWAP_ACTIVE %s",line);n++;if(sscanf(line,"%255s %31s",name,type)==2 && !strcmp(name,"/var/swap/pro68k.swap") && !strcmp(type,"file"))good++;}
 fclose(f);return n==1 && good==1;
}
int main(void)
{
 struct sample before,pre,after;unsigned long peak=0;unsigned long long checked=0;
 atexit(cleanup);
 setvbuf(stdout,NULL,_IOLBF,0);
 printf("SWAP_PRESSURE_BEGIN pid=%d page_bytes=%ld chunk_bytes=%lu max_chunks=%d reserve_kB=%lu\n",(int)getpid(),sysconf(_SC_PAGESIZE),CHUNK,MAX_CHUNKS,RESERVE_KB);
 if(!one_swapfile())return finish(2,"not_exactly_one_expected_file");
 before=sample();show("before",before);
 old_flags=fcntl(STDIN_FILENO,F_GETFL);if(old_flags<0 || fcntl(STDIN_FILENO,F_SETFL,old_flags|O_NONBLOCK)<0)return finish(2,"stdin_flags");
 while(chunks<MAX_CHUNKS){
  struct sample now=sample();
  if(now.available+now.swapfree<RESERVE_KB+CHUNK/1024)return finish(3,"headroom_reserve");
  void *p=mmap(NULL,CHUNK,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
  if(p==MAP_FAILED){perror("mmap");return finish(3,"mmap_failed");}
  unsigned c=chunks;areas[chunks++]=p;volatile uint32_t *words=p;
  for(unsigned long i=0;i<CHUNK/4;i++){
   words[i]=pattern((uint32_t)(c*(CHUNK/4)+i));
   if(!(i&16383) && cancelled())return finish(4,"cooperative_cancel");
  }
  pre=sample();if(pre.vmswap>peak)peak=pre.vmswap;show("allocated",pre);
  if(pre.vmswap>=MIN_SWAP_KB && pre.out>before.out)break;
 }
 pre=sample();show("before_readback",pre);
 if(pre.vmswap<MIN_SWAP_KB || pre.out<=before.out)return finish(5,"no_sufficient_swapout");
 printf("SWAP_READBACK_BEGIN order=reverse_chunks pid=%d VmSwap_kB=%lu pswpout=%llu pswpin=%llu\n",(int)getpid(),pre.vmswap,pre.out,pre.in);
 for(unsigned remaining=chunks;remaining>0;remaining--){
  unsigned c=remaining-1;
  volatile uint32_t *words=areas[c];
  for(unsigned long i=0;i<CHUNK/4;i++){
   uint32_t expected=pattern((uint32_t)(c*(CHUNK/4)+i)),got=words[i];
   if(got!=expected){printf("SWAP_DATA_MISMATCH chunk=%u word=%lu expected=%08lx got=%08lx\n",c,i,(unsigned long)expected,(unsigned long)got);return finish(6,"data_mismatch");}
   checked++;
   if(!(i&16383) && cancelled())return finish(4,"cooperative_cancel");
  }
 }
 after=sample();show("after_readback_before_free",after);
 if(after.in<=pre.in)return finish(7,"no_disk_swapin_during_readback");
 FILE *proof=fopen("/var/tmp/pro68k-swap/proof","wx");
 if(!proof){perror("proof");return finish(8,"proof_create");}
 fprintf(proof,"SWAP_DATA_VERIFIED bytes=%lu words=%llu peak_VmSwap_kB=%lu pswpout_before_readback=%llu pswpin_during_readback=%llu\n",chunks*CHUNK,checked,peak,pre.out-before.out,after.in-pre.in);
 if(fflush(proof) || fsync(fileno(proof))){perror("proof sync");fclose(proof);return finish(8,"proof_sync");}
 fclose(proof);
 printf("SWAP_PRESSURE_PASS pid=%d bytes=%lu verified_words=%llu peak_VmSwap_kB=%lu pswpout_before_readback=%llu pswpin_during_readback=%llu\n",(int)getpid(),chunks*CHUNK,checked,peak,pre.out-before.out,after.in-pre.in);
 return finish(0,"all_words_match_and_disk_swapin");
}
