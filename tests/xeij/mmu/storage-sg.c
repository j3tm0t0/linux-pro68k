/* SPDX-License-Identifier: GPL-2.0 */
/* Non-destructive MMU SG_IO checks. A WRITE to protected ID0 must be rejected. */
#include <stdio.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <scsi/sg.h>
static unsigned char data[512],sense[96],cdb[10];
static int check(int fd,int direction,int expected_key,int expected_asc,const char *name)
{
 sg_io_hdr_t h;memset(&h,0,sizeof(h));memset(sense,0,sizeof(sense));
 h.interface_id='S';h.cmd_len=10;h.mx_sb_len=sizeof(sense);h.dxfer_direction=direction;
 h.dxfer_len=sizeof(data);h.dxferp=data;h.cmdp=cdb;h.sbp=sense;h.timeout=10000;
 if(ioctl(fd,SG_IO,&h)<0){perror("SG_IO");return 1;}
 printf("SG %s status=%02x host=%04x driver=%04x sense=%02x/%02x/%02x resid=%d\n",name,h.status,h.host_status,h.driver_status,sense[0],sense[2]&15,sense[12],h.resid);
 if(h.host_status)return 1;
 if(expected_key==-2)return h.status!=2; /* XEiJ legacy target sense, as in raw test. */
 if(expected_key<0)return h.status || h.driver_status || h.resid;
 return h.status!=2 || h.sb_len_wr<14 || (sense[2]&15)!=expected_key || sense[12]!=expected_asc;
}
int main(void)
{
 int a=open("/dev/sg0",O_RDWR),b=open("/dev/sg1",O_RDWR),ret=0;
 if(a<0||b<0){perror("open sg");return 1;}
 cdb[0]=0x2a;cdb[8]=1;
 ret|=check(a,SG_DXFER_TO_DEV,7,0x27,"ID0 WRITE10 protected");
 cdb[1]=8;ret|=check(b,SG_DXFER_TO_DEV,5,0x24,"ID1 FUA rejected");
 memset(cdb,0,sizeof(cdb));cdb[0]=0x28;cdb[3]=1;cdb[8]=1;
 ret|=check(b,SG_DXFER_FROM_DEV,-2,0,"ID1 out-of-range READ10");
 memset(cdb,0,sizeof(cdb));cdb[0]=0x28;cdb[8]=1;
 ret|=check(b,SG_DXFER_FROM_DEV,-1,0,"ID1 READ10 after errors");
 ret|=memcmp(data,"X68SCSI1",8)!=0;close(a);close(b);
 if(!ret)puts("MMU_STORAGE_SG_PASS");
 return ret;
}
