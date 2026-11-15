/* SPDX-License-Identifier: GPL-2.0 */
/* Destructive test: disposable 8MiB ID1 only, with ID0 used for rejection tests. */
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/ioctl.h>
#include <scsi/sg.h>
static unsigned char data[4096], check[4096], sense[96];
static void zero(void *p,unsigned n) { volatile unsigned char *b=p; while(n--) *b++=0; }
static void fail(const char *what) { perror(what);exit(1); }
static void pattern(unsigned lba,unsigned blocks)
{
 unsigned i;
 for(i=0;i<blocks*512;i++)data[i]=(unsigned char)(((lba+i/512)*37)^((i%512)*13)^(i>>8)^0xa5);
 for(i=0;i<blocks;i++) {
  unsigned x=lba+i;data[i*512]=x>>24;data[i*512+1]=x>>16;
  data[i*512+2]=x>>8;data[i*512+3]=x;
 }
}
static void equal(unsigned n) { unsigned i;for(i=0;i<n;i++)if(data[i]!=check[i]){fprintf(stderr,"mismatch byte %u\n",i);exit(1);} }
static void sg(int fd,unsigned char *cdb,unsigned len,int direction,unsigned bytes,int key,int asc,const char *name)
{
 sg_io_hdr_t h;int r;
 zero(&h,sizeof(h));zero(sense,sizeof(sense));
 h.interface_id='S';h.cmd_len=len;h.mx_sb_len=sizeof(sense);h.dxfer_direction=direction;
 h.dxfer_len=bytes;h.dxferp=data;h.cmdp=cdb;h.sbp=sense;h.timeout=10000;
 r=ioctl(fd,SG_IO,&h);
 printf("SG %s rc=%d status=%02x host=%04x driver=%04x resid=%d response=%02x sense=%02x/%02x/%02x\n",
  name,r,h.status,h.host_status,h.driver_status,h.resid,sense[0],sense[2]&15,sense[12],sense[13]);
 if(r<0)fail("SG_IO");
 if(key==-2) {
  if(h.status!=2 || h.host_status) {
   fprintf(stderr,"Target CHECK CONDITION expected\n");exit(1);
  }
 } else if(key<0) { if(h.status||h.host_status||h.driver_status||h.resid){fprintf(stderr,"SG success expected\n");exit(1);} }
 else if(h.status!=2 || h.host_status || h.sb_len_wr<14 || (sense[2]&15)!=key || sense[12]!=asc) {
  fprintf(stderr,"SG rejection sense mismatch\n");exit(1);
 }
}
static void rw(int fd,unsigned lba,unsigned blocks,int writing)
{
 unsigned n=blocks*512;pattern(lba,blocks);
 if(lseek(fd,lba*512UL,SEEK_SET)<0)fail("seek");
 if(writing && write(fd,data,n)!=(int)n)fail("write");
 if(writing && fsync(fd))fail("fsync");
 if(lseek(fd,lba*512UL,SEEK_SET)<0 || read(fd,check,n)!=(int)n)fail("read");
 equal(n);printf("%s LBA=%u blocks=%u MATCH\n",writing?"WRITE_READ":"PERSIST_READ",lba,blocks);
}
int main(int argc,char **argv)
{
 int fd,s0,s1,writing;unsigned char c[16];unsigned i;
 const unsigned lba[]={17,1021,16383,41,57},blocks[]={1,8,1,1,8};
 if(argc!=2 || (argv[1][0]!='w' && argv[1][0]!='c'))return 2;
 writing=argv[1][0]=='w';
 fd=open("/dev/sdb",writing?O_RDWR:O_RDONLY);if(fd<0)fail("open sdb");
 s0=open("/dev/sg0",O_RDWR);s1=open("/dev/sg1",O_RDWR);if(s0<0||s1<0)fail("open sg");
 if(writing) {
  for(i=0;i<3;i++)rw(fd,lba[i],blocks[i],1);
  zero(c,sizeof(c));c[0]=0x0a;c[3]=41;c[4]=1;pattern(41,1);
  sg(s1,c,6,SG_DXFER_TO_DEV,512,-1,0,"ID1 WRITE6");
  zero(c,sizeof(c));c[0]=0x2a;c[5]=57;c[8]=8;pattern(57,8);
  sg(s1,c,10,SG_DXFER_TO_DEV,4096,-1,0,"ID1 WRITE10 4KiB");
  zero(c,sizeof(c));c[0]=0x35;sg(s1,c,10,SG_DXFER_NONE,0,-1,0,"ID1 SYNCHRONIZE CACHE");
 }
 for(i=0;i<5;i++)rw(fd,lba[i],blocks[i],0);
 zero(c,sizeof(c));c[0]=0x0a;c[3]=77;c[4]=1;
 sg(s0,c,6,SG_DXFER_TO_DEV,512,7,0x27,"ID0 WRITE6 protected");
 zero(c,sizeof(c));c[0]=0x2a;c[5]=77;c[8]=1;
 sg(s0,c,10,SG_DXFER_TO_DEV,512,7,0x27,"ID0 WRITE10 protected");
 sg(s1,c,10,SG_DXFER_FROM_DEV,512,5,0x24,"ID1 WRITE10 wrong direction");
 c[1]=8;sg(s1,c,10,SG_DXFER_TO_DEV,512,5,0x24,"ID1 WRITE10 unsupported FUA");
 c[1]=0;c[9]=1;sg(s1,c,10,SG_DXFER_TO_DEV,512,5,0x24,"ID1 WRITE10 linked control");
 c[9]=0;c[8]=2;sg(s1,c,10,SG_DXFER_TO_DEV,512,5,0x24,"ID1 WRITE10 wrong length");
 zero(c,sizeof(c));c[0]=4;
 sg(s0,c,6,SG_DXFER_NONE,0,7,0x27,"ID0 FORMAT protected");
 sg(s1,c,6,SG_DXFER_NONE,0,7,0x27,"ID1 FORMAT protected");
 zero(c,sizeof(c));c[0]=0xaa;c[9]=1;
 sg(s1,c,12,SG_DXFER_TO_DEV,512,7,0x27,"ID1 WRITE12 unsupported");
 /* Target-generated CHECK CONDITION, then a valid read: exercise autosense. */
 zero(c,sizeof(c));c[0]=0x28;c[3]=1;c[8]=1;
 sg(s1,c,10,SG_DXFER_FROM_DEV,512,-2,0,"ID1 out-of-range READ10 (legacy sense limitation)");
 zero(c,sizeof(c));c[0]=0x28;c[5]=17;c[8]=1;
 sg(s1,c,10,SG_DXFER_FROM_DEV,512,-1,0,"ID1 read after errors");
 for(i=0;i<512;i++)check[i]=data[i];
 pattern(17,1);equal(512); /* Verify the successful raw read too. */
 if(lseek(fd,17*512UL,SEEK_SET)<0 || read(fd,check,512)!=512)fail("final read");
 equal(512);
 close(s0);close(s1);close(fd);
 printf("SCSI_%s_PASS\n",writing?"WRITE":"PERSIST");return 0;
}
