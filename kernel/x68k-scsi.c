// SPDX-License-Identifier: GPL-2.0
/* X68000 internal Fujitsu MB89352. Initial, read-only, asynchronous PIO host.
 * One command at a time, no disconnect/reselection, DMA or synchronous SCSI.
 */
#include <linux/init.h>
#include <linux/delay.h>
#include <linux/jiffies.h>
#include <linux/mutex.h>
#include <linux/module.h>
#include <linux/scatterlist.h>
#include <linux/slab.h>
#include <scsi/scsi.h>
#include <scsi/scsi_cmnd.h>
#include <scsi/scsi_common.h>
#include <scsi/scsi_device.h>
#include <scsi/scsi_host.h>
#define SPC(n) (*(volatile u8 *)(0xe96020 + (n)))
#define BDID 0x01
#define SCTL 0x03
#define SCMD 0x05
#define TMOD 0x07
#define INTS 0x09
#define PSNS 0x0b
#define SSTS 0x0d
#define SERR 0x0f
#define PCTL 0x11
#define DREG 0x15
#define TEMP 0x17
#define TCH 0x19
#define TCM 0x1b
#define TCL 0x1d
#define I_DISCONNECT 0x20
#define I_COMPLETE 0x10
#define I_SERVICE 0x08
#define I_TIMEOUT 0x04
#define I_ERROR 0x03
#define S_EMPTY 0x01
#define S_FULL 0x02
#define PH_DATA_IN 1
#define PH_COMMAND 2
#define PH_STATUS 3
#define PH_MESSAGE_IN 7
#define MAX_TRANSFER 4096
struct x68k_spc {
 struct mutex mutex;
 u8 *buffer;
};
static void controller_reset(void)
{
 SPC(SCTL)=0xc0; SPC(SCMD)=0; SPC(TMOD)=0; SPC(PCTL)=0;
 SPC(TEMP)=0; SPC(TCH)=0; SPC(TCM)=0; SPC(TCL)=0;
 SPC(INTS)=0xff; SPC(BDID)=7;
 udelay(400);
 SPC(SCTL)=0x18; /* Arbitration + parity; no interrupts or reselection. */
}
static void reset_bus(void)
{
 controller_reset();
 SPC(SCMD)=0x10; /* Assert SCSI RST, then allow target recovery. */
 udelay(500); SPC(SCMD)=0; msleep(250); SPC(INTS)=0xff;
}
static void set_count(unsigned int n)
{ SPC(TCH)=n>>16; SPC(TCM)=n>>8; SPC(TCL)=n; }
static int wait_phase(unsigned long deadline)
{
 for (;;) {
  u8 phase=SPC(PSNS), ints=SPC(INTS);
  if (ints & (I_TIMEOUT|I_ERROR)) return -EIO;
  if (phase & 0x80) return phase&7;
  if (!(phase&8)) return -ENOTCONN;
  if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
  cond_resched(); cpu_relax();
 }
}
/* Return the bytes actually transferred. FIFO status takes precedence over
 * SERVICE REQUIRED, so the last bytes are drained after the target changes phase.
 */
static int transfer(unsigned int phase, u8 *buffer, unsigned int length,
 unsigned long deadline)
{
 unsigned int done=0;
 SPC(INTS)=0xff; set_count(length); SPC(PCTL)=0x80|phase;
 SPC(SCMD)=0x84; /* TRANSFER, programmed I/O. */
 for (;;) {
  u8 state=SPC(SSTS), ints=SPC(INTS);
  if (phase&1) {
   if (done<length && !(state&S_EMPTY)) buffer[done++]=SPC(DREG);
  } else if (done<length && !(state&S_FULL)) {
   SPC(DREG)=buffer[done++];
  }
  if (ints & (I_ERROR|I_TIMEOUT)) return -EIO;
  if (ints&I_DISCONNECT) {
   if (phase==PH_MESSAGE_IN && done==length) { SPC(INTS)=ints; return done; }
   return -EIO;
  }
  if (ints & (I_COMPLETE|I_SERVICE)) {
   if ((phase&1) && done<length && !(SPC(SSTS)&S_EMPTY)) continue;
   SPC(INTS)=ints;
   return done;
  }
  if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
  if (!(done&255)) cond_resched();
 }
}
static int select_target(unsigned int id, unsigned long deadline)
{
 SPC(INTS)=0xff; SPC(PCTL)=0; SPC(TEMP)=0x80|(1U<<id);
 /* About 250 ms at the x68k 5 MHz SPC clock (NetBSD x68k values). */
 SPC(TCH)=2; SPC(TCM)=113; SPC(TCL)=3; SPC(SCMD)=0x20;
 while (!(SPC(INTS)&(I_COMPLETE|I_TIMEOUT|I_ERROR))) {
  if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
  cond_resched(); cpu_relax();
 }
 if (SPC(INTS)&I_TIMEOUT) {
  SPC(TEMP)=0; set_count(0); SPC(INTS)=0xff;
  return -ENODEV;
 }
 if (SPC(INTS)&I_ERROR) return -EIO;
 SPC(INTS)=0xff;
 return 0;
}
static bool read_command(const struct scsi_cmnd *cmd)
{
 if (cmd->cmd_len!=COMMAND_SIZE(cmd->cmnd[0])) return false;
 if (cmd->sc_data_direction==DMA_TO_DEVICE ||
     cmd->sc_data_direction==DMA_BIDIRECTIONAL) return false;
 switch (cmd->cmnd[0]) {
 case TEST_UNIT_READY: case REQUEST_SENSE: case INQUIRY:
 case MODE_SENSE: case MODE_SENSE_10: case READ_CAPACITY:
 case READ_6: case READ_10: case READ_12: case READ_16:
 case REPORT_LUNS: case ALLOW_MEDIUM_REMOVAL:
  return true;
 case SERVICE_ACTION_IN_16:
  return (cmd->cmnd[1]&0x1f)==SAI_READ_CAPACITY_16;
 default: return false;
 }
}
static int execute_command(unsigned int target, const u8 *cdb, unsigned int cdb_len,
 u8 *buffer, unsigned int length, unsigned int *received, u8 *status)
{
 unsigned long deadline=jiffies+5*HZ;
 int ret, phase, count;
 u8 message=0;
 bool got_status=false, got_message=false;
 *received=0; *status=0;
 ret=select_target(target,deadline);
 if (ret) return ret;
 for (count=0;count<8;count++) {
  phase=wait_phase(deadline);
  if (phase<0) return phase;
  switch (phase) {
  case PH_COMMAND:
   ret=transfer(phase,(u8 *)cdb,cdb_len,deadline);
   if (ret==cdb_len) ret=0; else if (ret>=0) ret=-EIO;
   break;
  case PH_DATA_IN:
   if (*received || !length) return -EIO;
   ret=transfer(phase,buffer,length,deadline);
   if (ret>=0) { *received=ret; ret=0; }
   break;
  case PH_STATUS:
   ret=transfer(phase,status,1,deadline);
   got_status=ret==1; ret=got_status?0:-EIO;
   break;
  case PH_MESSAGE_IN:
   ret=transfer(phase,&message,1,deadline);
   got_message=ret==1 && message==0; ret=got_message?0:-EIO;
   break;
  default: return -EIO;
  }
  if (ret || got_message) break;
 }
 return ret?ret:(got_status && got_message?0:-EIO);
}
static enum scsi_qc_status queue_command(struct Scsi_Host *host,
 struct scsi_cmnd *cmd)
{
 struct x68k_spc *spc=shost_priv(host);
 unsigned int length=scsi_bufflen(cmd), received=0;
 int ret;
 u8 status=0;
 scsi_set_resid(cmd,length);
 if (!read_command(cmd)) {
  scsi_build_sense(cmd,0,DATA_PROTECT,0x27,0);
  scsi_done(cmd); return 0;
 }
 if (length>MAX_TRANSFER || cmd->device->lun || cmd->device->id>=7) {
  cmd->result=DID_ERROR<<16; scsi_done(cmd); return 0;
 }
 mutex_lock(&spc->mutex);
 ret=execute_command(cmd->device->id,cmd->cmnd,cmd->cmd_len,
  spc->buffer,length,&received,&status);
 if (!ret && received) {
  /* Report this host's enforced read-only policy through MODE SENSE too. */
  if (cmd->cmnd[0]==MODE_SENSE && received>=3) spc->buffer[2]|=0x80;
  if (cmd->cmnd[0]==MODE_SENSE_10 && received>=4) spc->buffer[3]|=0x80;
  if (sg_copy_from_buffer(scsi_sglist(cmd),scsi_sg_count(cmd),
      spc->buffer,received)!=received) ret=-EIO;
  else scsi_set_resid(cmd,length-received);
 }
 if (!ret && status==SAM_STAT_CHECK_CONDITION && cmd->cmnd[0]!=REQUEST_SENSE) {
  u8 sense_cdb[6], sense_status;
  unsigned int sense_length;
  memset(sense_cdb,0,sizeof(sense_cdb));
  sense_cdb[0]=REQUEST_SENSE; sense_cdb[4]=SCSI_SENSE_BUFFERSIZE;
  ret=execute_command(cmd->device->id,sense_cdb,sizeof(sense_cdb),
   spc->buffer,SCSI_SENSE_BUFFERSIZE,&sense_length,&sense_status);
  if (!ret && sense_status==SAM_STAT_GOOD) {
   memset(cmd->sense_buffer,0,SCSI_SENSE_BUFFERSIZE);
   memcpy(cmd->sense_buffer,spc->buffer,sense_length);
  } else if (!ret) ret=-EIO;
 }
 if (ret && ret!=-ENODEV) {
  pr_warn_ratelimited("x68k-spc: target %u opcode %02x error %d, INTS=%02x PSNS=%02x SERR=%02x\n",
   cmd->device->id,cmd->cmnd[0],ret,SPC(INTS),SPC(PSNS),SPC(SERR));
  reset_bus();
 }
 cmd->result=ret==0?status:(ret==-ENODEV?DID_NO_CONNECT:
  ret==-ETIMEDOUT?DID_TIME_OUT:DID_ERROR)<<16;
 mutex_unlock(&spc->mutex);
 scsi_done(cmd);
 return 0;
}
static int reset_host(struct scsi_cmnd *cmd)
{
 struct x68k_spc *spc=shost_priv(cmd->device->host);
 mutex_lock(&spc->mutex); reset_bus(); mutex_unlock(&spc->mutex);
 return SUCCESS;
}
static const struct scsi_host_template host_template={
 .module=THIS_MODULE, .name="X68000 MB89352 read-only PIO",
 .proc_name="x68k-spc", .queuecommand=queue_command,
 .queuecommand_may_block=1, .eh_host_reset_handler=reset_host,
 .can_queue=1, .cmd_per_lun=1, .this_id=7,
 .sg_tablesize=SG_ALL, .max_sectors=MAX_TRANSFER/512,
};
static int __init x68k_scsi_init(void)
{
 struct Scsi_Host *host;
 struct x68k_spc *spc;
 int ret;
 host=scsi_host_alloc(&host_template,sizeof(*spc));
 if (!host) return -ENOMEM;
 spc=shost_priv(host); mutex_init(&spc->mutex);
 spc->buffer=kmalloc(MAX_TRANSFER,GFP_KERNEL);
 if (!spc->buffer) { scsi_host_put(host); return -ENOMEM; }
 host->max_id=7; host->max_lun=1; host->max_cmd_len=16;
 controller_reset();
 ret=scsi_add_host(host,NULL);
 if (ret) { kfree(spc->buffer); scsi_host_put(host); return ret; }
 pr_info("x68k-spc: internal MB89352 at 0xe96020, initiator 7, read-only PIO\n");
 scsi_scan_host(host);
 return 0;
}
device_initcall(x68k_scsi_init);
