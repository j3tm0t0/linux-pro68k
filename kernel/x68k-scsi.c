// SPDX-License-Identifier: GPL-2.0
/* X68000 internal Fujitsu MB89352. Asynchronous PIO host; read-only unless ID 1 is explicitly enabled.
 * One command at a time, no disconnect/reselection, DMA or synchronous SCSI.
 */
#include <linux/init.h>
#include <linux/delay.h>
#include <linux/jiffies.h>
#include <linux/mutex.h>
#include <linux/module.h>
#include <linux/scatterlist.h>
#include <linux/slab.h>
#include <linux/unaligned.h>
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
#define PH_DATA_OUT 0
#define PH_DATA_IN 1
#define PH_COMMAND 2
#define PH_STATUS 3
#define PH_MESSAGE_IN 7
#define MAX_TRANSFER 4096
struct x68k_spc {
 struct mutex mutex;
 u8 *buffer;
};
/* One target from 1 to 6 may be written (x68k_scsi_write_id=, #79); every
 * other target, and always ID 0 (the Human68k boot disk), stays read-only. */
static int write_id=-1;
static int __init enable_write_id(char *value)
{
 write_id=-1; /* a later invalid value disables writes again */
 if (value[0]>='1' && value[0]<='6' && !value[1]) write_id=value[0]-'0';
 else pr_warn("x68k-spc: write target must be 1-6; keeping all targets read-only\n");
 return 1;
}
__setup("x68k_scsi_write_id=",enable_write_id);
/* The BSP's vector 0x6c handler moves asserted INTS bits into
 * x68k_spc_ints and acknowledges them at the SPC (#88). Read and clear both. */
extern u8 x68k_spc_ints;
extern int x68k_spc_busy;
static u8 ints_read(void)
{
 unsigned long flags; u8 v;
 local_irq_save(flags); v=x68k_spc_ints|SPC(INTS); local_irq_restore(flags);
 return v;
}
static void ints_clear(u8 mask)
{
 unsigned long flags;
 local_irq_save(flags); x68k_spc_ints&=~mask; SPC(INTS)=mask; local_irq_restore(flags);
}
/* Each command runs at IPL 1 from selection to bus free: the real XVI
 * raised the level-1 SPC interrupt in states the handler cannot
 * acknowledge (#88), and the handler must not clear INTS bits that this
 * polled state machine is about to act on. Timer, SCC and keyboard
 * (levels 5-6) are still taken; nothing here sleeps or reschedules. */
static unsigned long mask_level1(void)
{
 unsigned long sr;
 asm volatile("movew %%sr,%0\n\toriw #0x0100,%%sr" : "=d"(sr) : : "memory");
 return sr;
}
static void unmask_level1(unsigned long sr)
{
 asm volatile("movew %0,%%sr" : : "d"(sr) : "memory");
}
/* The sequences below follow the X68000 SCSI ROM (XEiJ misc/scsi16.s),
 * which is what the real hardware is known to work with.
 * misc/scsi16.s is Copyright (C) 2003-2025 Makoto Kamada, part of XEiJ
 * (X68000 Emulator in Java, https://stdkmd.net/xeij/) under the XEiJ
 * License. The C code here was written by studying it. */
static void controller_reset(void)
{
 SPC(SCTL)=0x90; /* Reset and disable, arbitration (ROM: RD|AE). */
 SPC(SCMD)=0; SPC(TMOD)=0; SPC(PCTL)=0;
 SPC(TEMP)=0; SPC(TCH)=0; SPC(TCM)=0; SPC(TCL)=0;
 ints_clear(0xff); SPC(BDID)=7;
 SPC(SCTL)=0x10; /* Arbitration; no parity check, interrupts or reselection. */
 SPC(PSNS)=0; /* SDGC (write side of PSNS), as the XVI ROM does. */
 udelay(400);
}
static void reset_bus(void)
{
 controller_reset();
 SPC(SCMD)=0x10; /* Assert SCSI RST. */
 udelay(500); SPC(SCMD)=0;
 msleep(2000); /* ROM: 2 s for targets to recover. */
 ints_clear(0xff);
}
static void set_count(unsigned int n)
{ SPC(TCH)=n>>16; SPC(TCM)=n>>8; SPC(TCL)=n; }
static unsigned int get_count(void)
{ return SPC(TCH)<<16 | SPC(TCM)<<8 | SPC(TCL); }
static int wait_phase(unsigned long deadline)
{
 for (;;) {
  u8 phase=SPC(PSNS), ints=ints_read();
  if (ints & (I_TIMEOUT|I_ERROR)) return -EIO;
  if (phase & 0x80) return phase&7;
  if (!(phase&0x18)) return -ENOTCONN; /* Neither BSY nor SEL. */
  if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
  cpu_relax();
 }
}
/* Wait for REQ in the expected phase (ROM: PCTL from PSNS, then REQ=1). */
static int wait_req(unsigned int phase, unsigned long deadline)
{
 u8 p;
 SPC(PCTL)=phase;
 while (!((p=SPC(PSNS))&0x80)) {
  if (!(p&0x08)) return -ENOTCONN;
  if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
  cpu_relax();
 }
 return (p&7)==phase ? 0 : -EIO;
}
/* One byte by manual REQ/ACK through TEMP (ROM dataout_cpu/datain_cpu),
 * used for command, status and message in. With TRANSFER the SPC kept ACK
 * asserted after the last message-in byte on the real XVI (INTS=10
 * PSNS=4f, #88). */
static int handshake(unsigned int phase, u8 *byte, unsigned long deadline)
{
 int ret=wait_req(phase,deadline);
 if (ret) return ret;
 if (!(phase&1)) SPC(TEMP)=*byte;
 SPC(SCMD)=0xec; /* Set ACK (intercept, program transfer). */
 while (SPC(PSNS)&0x80) {
  if (time_after_eq(jiffies,deadline)) { SPC(SCMD)=0xcc; return -ETIMEDOUT; }
  cpu_relax();
 }
 if (phase&1) *byte=SPC(TEMP);
 SPC(SCMD)=0xcc; /* Reset ACK. */
 return 0;
}
static int send_command(const u8 *cdb, unsigned int len, unsigned long deadline)
{
 unsigned int i;
 int ret;
 for (i=0;i<len;i++) {
  ret=handshake(PH_COMMAND,(u8 *)&cdb[i],deadline);
  if (ret) return ret;
 }
 return 0;
}
/* Data phases use TRANSFER without the Program Transfer bit (SCMD=$80) and
 * the CPU moving each byte through DREG: the board makes DTACK for DREG
 * from the SPC's DREQ, so with SCMD bit 2 set a DREG access ended in a bus
 * error on the real XVI (#88). DREG is only touched while the FIFO has
 * room/data and no interrupt condition has been raised. Returns the bytes
 * that crossed the SCSI bus. */
static int transfer(unsigned int phase, u8 *buffer, unsigned int length,
 unsigned long deadline)
{
 unsigned int done=0, sent;
 u8 ints;
 int ret=wait_req(phase,deadline);
 if (ret) return ret;
 ints_clear(0xff); set_count(length);
 SPC(SCMD)=0x80;
 while ((SPC(SSTS)&0xf0)!=0xb0) { /* ROM: wait for INIT|BUSY|TRIP. */
  if (ints_read()) break;
  if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
 }
 if (phase&1) {
  for (;;) {
   ints=ints_read();
   if (ints & (0xc0|I_ERROR|I_TIMEOUT|I_DISCONNECT)) return -EIO;
   /* Drain the FIFO first: SERVICE REQUIRED can precede the last bytes. */
   if (done<length && !(SPC(SSTS)&S_EMPTY)) { buffer[done++]=SPC(DREG); continue; }
   if (ints & (I_COMPLETE|I_SERVICE)) break;
   if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
  }
  ints_clear(ints);
  return done;
 }
 for (;;) {
  ints=ints_read();
  if (ints) break; /* ROM: stop feeding DREG on any interrupt condition. */
  if (done<length && !(SPC(SSTS)&S_FULL)) { SPC(DREG)=buffer[done++]; continue; }
  if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
 }
 /* ROM: Command Complete is the normal end; SERVICE REQUIRED means the
  * target changed phase early (status is still collected). */
 if (ints & ~(I_COMPLETE|I_SERVICE)) return -EIO;
 /* The FIFO may hold bytes the target never took: count from TC, read
  * before INTS is cleared. */
 sent=get_count();
 ints_clear(ints);
 if (sent>length || length-sent>done) return -EIO;
 return length-sent;
}
static int select_target(unsigned int id, unsigned long deadline)
{
 u8 ints;
 /* ROM: wait until the previous command has really ended (no
  * INIT/TARG/BUSY/TRIP/RST in SSTS). Otherwise a late Command Complete
  * was taken for this selection on the real XVI (SEL without BSY, #88). */
 while (SPC(SSTS)&0xf8) {
  if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
  cpu_relax();
 }
 SPC(PCTL)=0; SPC(TEMP)=0x80|(1U<<id);
 /* ROM values: response timeout (9*65536+196*256+15)*400 ns = about 256 ms. */
 SPC(TCH)=9; SPC(TCM)=196; SPC(TCL)=3;
 ints_clear(0xff);
 SPC(SCMD)=0x20;
 while (!(ints=ints_read())) {
  if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
  cpu_relax();
 }
 if (ints&I_TIMEOUT) {
  /* ROM: drop the target ID, give about 240 us for a late BSY, clear TO
   * only after that, then wait for the second TO or a late CC. */
  SPC(TEMP)=0; SPC(TCH)=0; SPC(TCM)=2; SPC(TCL)=88;
  ints_clear(I_TIMEOUT);
  while (!(ints=ints_read())) {
   if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
   cpu_relax();
  }
  if (ints & ~(I_COMPLETE|I_TIMEOUT)) return -EIO;
  if (!(ints&I_COMPLETE)) {
   /* ROM selection_timeout_2nd: clearing this second TO (TC now 0)
    * ends the selection; wait for the SPC to go non-busy, clear again,
    * and a late BSY may still have made us initiator. */
   ints_clear(ints);
   while (SPC(SSTS)&0x20) { /* SPC busy */
    if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
    cpu_relax();
   }
   ints_clear(0xff);
   return SPC(SSTS)&0x80 ? 0 : -ENODEV;
  }
 }
 if (ints&I_ERROR) return -EIO;
 ints_clear(0xff);
 /* Command Complete without becoming initiator is not a selection. */
 return SPC(SSTS)&0x80 ? 0 : -EIO;
}
/* After COMMAND COMPLETE the target releases BSY; report completion only
 * once the bus is free so the next selection starts from an idle bus. */
static int wait_bus_free(unsigned long deadline)
{
 while ((SPC(PSNS)&0x18) || (SPC(SSTS)&0xf8)) {
  if (time_after_eq(jiffies,deadline)) return -ETIMEDOUT;
  cpu_relax();
 }
 return 0;
}
/* 0: permitted, 1: write protected, 2: malformed/unsupported direction.
 * Validate before touching the bus, including commands arriving through SG_IO.
 */
static int command_policy(struct scsi_cmnd *cmd)
{
 const u8 *cdb=cmd->cmnd;
 unsigned int blocks;
 bool writable=cmd->device->id==write_id;
 if (cmd->cmd_len!=COMMAND_SIZE(cdb[0]) || cdb[cmd->cmd_len-1]) return 2;
 switch (cdb[0]) {
 case WRITE_6: case WRITE_10:
  if (!writable) return 1;
  if (cdb[0]==WRITE_6) {
   if (cdb[1]&0xe0) return 2; /* LUN is supplied by the host, not CDB bits. */
   blocks=cdb[4]?cdb[4]:256;
  } else {
   if (cdb[1] || cdb[6]) return 2; /* No FUA/DPO/protection/group support. */
   blocks=get_unaligned_be16(&cdb[7]);
  }
  return cmd->sc_data_direction==DMA_TO_DEVICE && blocks &&
   blocks<=MAX_TRANSFER/512 && scsi_bufflen(cmd)==blocks*512?0:2;
 case SYNCHRONIZE_CACHE:
  if (!writable) return 1;
  return !cdb[1] && !cdb[6] && cmd->sc_data_direction==DMA_NONE &&
   !scsi_bufflen(cmd)?0:2;
 case TEST_UNIT_READY: case ALLOW_MEDIUM_REMOVAL:
  return cmd->sc_data_direction==DMA_NONE && !scsi_bufflen(cmd)?0:2;
 case REQUEST_SENSE: case INQUIRY: case MODE_SENSE: case MODE_SENSE_10:
 case READ_CAPACITY: case READ_6: case READ_10: case READ_12: case READ_16:
 case REPORT_LUNS:
  return cmd->sc_data_direction==DMA_FROM_DEVICE?0:2;
 case SERVICE_ACTION_IN_16:
  return (cdb[1]&0x1f)==SAI_READ_CAPACITY_16 &&
   cmd->sc_data_direction==DMA_FROM_DEVICE?0:2;
 default: return 1; /* Includes FORMAT, MODE SELECT, WRITE SAME and UNMAP. */
 }
}
static int run_command(unsigned int target, const u8 *cdb, unsigned int cdb_len,
 u8 *buffer, unsigned int length, enum dma_data_direction direction,
 unsigned int *received, u8 *status, unsigned long deadline)
{
 int ret, phase, count;
 u8 message=0;
 bool got_status=false;
 ret=select_target(target,deadline);
 if (ret) return ret;
 for (count=0;count<8;count++) {
  phase=wait_phase(deadline);
  if (phase<0) return phase;
  switch (phase) {
  case PH_COMMAND:
   ret=send_command(cdb,cdb_len,deadline);
   break;
  case PH_DATA_OUT:
  case PH_DATA_IN:
   if (*received || !length ||
       (phase==PH_DATA_IN && direction!=DMA_FROM_DEVICE) ||
       (phase==PH_DATA_OUT && direction!=DMA_TO_DEVICE)) return -EIO;
   ret=transfer(phase,buffer,length,deadline);
   if (ret>=0) {
    *received=ret; /* A short transfer is reported through resid. */
    ret=0;
   }
   break;
  case PH_STATUS:
   ret=handshake(phase,status,deadline);
   got_status=!ret;
   break;
  case PH_MESSAGE_IN:
   ret=handshake(phase,&message,deadline);
   if (ret) return ret;
   if (message || !got_status) return -EIO;
   return wait_bus_free(deadline);
  default: return -EIO;
  }
  if (ret) return ret;
 }
 return -EIO;
}
static int execute_command(unsigned int target, const u8 *cdb, unsigned int cdb_len,
 u8 *buffer, unsigned int length, enum dma_data_direction direction,
 unsigned int *received, u8 *status)
{
 unsigned long sr=mask_level1();
 int ret;
 x68k_spc_busy=1;
 *received=0; *status=0;
 ret=run_command(target,cdb,cdb_len,buffer,length,direction,received,status,
  jiffies+5*HZ);
 /* An aborted command may leave the SPC mid-transfer; quiesce the chip
  * before level 1 is allowed again. queue_command resets the bus. */
 if (ret && ret!=-ENODEV) controller_reset();
 x68k_spc_busy=0;
 unmask_level1(sr);
 return ret;
}
static enum scsi_qc_status queue_command(struct Scsi_Host *host,
 struct scsi_cmnd *cmd)
{
 struct x68k_spc *spc=shost_priv(host);
 unsigned int length=scsi_bufflen(cmd), received=0;
 int ret, policy;
 u8 status=0;
 scsi_set_resid(cmd,length);
 if ((policy=command_policy(cmd))) {
  scsi_build_sense(cmd,0,policy==1?DATA_PROTECT:ILLEGAL_REQUEST,policy==1?0x27:0x24,0);
  scsi_done(cmd); return 0;
 }
 if (length>MAX_TRANSFER || cmd->device->lun || cmd->device->id>=7) {
  cmd->result=DID_ERROR<<16; scsi_done(cmd); return 0;
 }
 mutex_lock(&spc->mutex);
 if (cmd->sc_data_direction==DMA_TO_DEVICE &&
     sg_copy_to_buffer(scsi_sglist(cmd),scsi_sg_count(cmd),spc->buffer,length)!=length) {
  cmd->result=DID_ERROR<<16;
  mutex_unlock(&spc->mutex); scsi_done(cmd); return 0;
 }
 ret=execute_command(cmd->device->id,cmd->cmnd,cmd->cmd_len,
  spc->buffer,length,cmd->sc_data_direction,&received,&status);
 if (!ret && received && cmd->sc_data_direction==DMA_FROM_DEVICE) {
  /* Reflect the same host policy in sd and raw SG_IO MODE SENSE replies. */
  if (cmd->cmnd[0]==MODE_SENSE && received>=3) {
   if (cmd->device->id!=write_id) spc->buffer[2]|=0x80;
  }
  if (cmd->cmnd[0]==MODE_SENSE_10 && received>=4) {
   if (cmd->device->id!=write_id) spc->buffer[3]|=0x80;
  }
  if (sg_copy_from_buffer(scsi_sglist(cmd),scsi_sg_count(cmd),
      spc->buffer,received)!=received) ret=-EIO;
  else scsi_set_resid(cmd,length-received);
 } else if (!ret) scsi_set_resid(cmd,length-received);
 if (!ret && status==SAM_STAT_CHECK_CONDITION && cmd->cmnd[0]!=REQUEST_SENSE) {
  u8 sense_cdb[6], sense_status;
  unsigned int sense_length;
  memset(sense_cdb,0,sizeof(sense_cdb));
  sense_cdb[0]=REQUEST_SENSE; sense_cdb[4]=SCSI_SENSE_BUFFERSIZE;
  ret=execute_command(cmd->device->id,sense_cdb,sizeof(sense_cdb),
   spc->buffer,SCSI_SENSE_BUFFERSIZE,DMA_FROM_DEVICE,&sense_length,&sense_status);
  /* Accept only fixed (70h/71h, >=8 bytes) or descriptor (72h/73h) sense. */
  if (!ret && sense_status==SAM_STAT_GOOD && sense_length>=8 &&
      (spc->buffer[0]&0x7c)==0x70) {
   memset(cmd->sense_buffer,0,SCSI_SENSE_BUFFERSIZE);
   memcpy(cmd->sense_buffer,spc->buffer,sense_length);
   cmd->sense_len=sense_length;
  }
  /* A sense reply that is not in fixed/descriptor format leaves CHECK
   * CONDITION without sense data: the command itself completed, so it is
   * not a transport error and needs no bus reset. */
 }
 if (ret && ret!=-ENODEV) {
  pr_warn_ratelimited("x68k-spc: target %u opcode %02x error %d, INTS=%02x PSNS=%02x SERR=%02x\n",
   cmd->device->id,cmd->cmnd[0],ret,ints_read(),SPC(PSNS),SPC(SERR));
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
 .module=THIS_MODULE, .name="X68000 MB89352 PIO",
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
 if (write_id>0)
  pr_info("x68k-spc: internal MB89352 at 0xe96020, initiator 7, PIO, writable target %d\n",write_id);
 else
  pr_info("x68k-spc: internal MB89352 at 0xe96020, initiator 7, PIO, writable target none\n");
 scsi_scan_host(host);
 return 0;
}
device_initcall(x68k_scsi_init);
