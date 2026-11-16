#!/usr/bin/env python3
"""Independent GNU sleep diagnosis using host deadlines, never guest sleep as watchdog."""
from pathlib import Path
import os,subprocess,time,re,json,hashlib,argparse
from sleep_markers import after_status
p=argparse.ArgumentParser();p.add_argument("--probes",action="store_true");p.add_argument("--load",action="store_true");p.add_argument("--gui",action="store_true");a=p.parse_args()
if a.load and not a.probes:p.error("--load requires --probes")
r=Path(__file__).resolve().parents[3];os.chdir(r);run=r/'build/xeij';run.mkdir(parents=True,exist_ok=True);out=r/('build/sleep-load' if a.load else 'build/sleep-probes' if a.probes else 'build/sleep-corrected');out.mkdir(exist_ok=True)
root_name='sleep-probes-root.cpio.gz' if a.probes else 'debian-disk-tools-v2.cpio.gz'
port=54384;case_results=[]
def serial():return (run/'console.log').read_bytes() if (run/'console.log').exists() else b''
def wait(test,seconds=90):
 deadline=time.monotonic()+seconds
 while time.monotonic()<deadline:
  if test():return True
  time.sleep(.1)
 return False
def command(name,text):
 p=run/name
 if not wait(lambda:not p.exists(),15):raise TimeoutError(name)
 tmp=p.with_suffix('.tmp');tmp.write_text(text+'\n');tmp.replace(p)
def shell(text,marker,seconds=90):
 start=len(serial());command('serial.cmd','send '+text)
 if not wait(lambda:re.search(rb'(?:^|\n)'+re.escape(marker)+rb'\r?\n',serial()[start:]) is not None,seconds):raise TimeoutError(text)
 return serial()[start:]
for name in ['console.log','agent.cmd','serial.cmd']:(run/name).unlink(missing_ok=True)
elog=out/'emulator.log';ef=elog.open('w');cf=(out/'capture.log').open('w');cap=None
initial={f:hashlib.sha256((r/'artifacts'/f).read_bytes()).hexdigest() for f in ['linux-mmu-debian-disk.bin','mmu-debian-disk.config','System-mmu-debian-disk.map',root_name,'linux-stub.bin','sleep-id0.hds','sleep-id1.hds']}
env=dict(os.environ,PRO68K_SERIAL_PORT=str(port))
emu=subprocess.Popen(['scripts/run-xeij.sh','-model=060turbo','-mpu=6','-clock=75','-localmemory=128','-onatstartup=off','-fd0=none','-fd1=none','-hf0=none','-boot=sc0','-sc0='+str(r/'artifacts/sleep-id0.hds'),'-sc1='+str(r/'artifacts/sleep-id1.hds'),'-frmstat=iconified','-xxxopen=off'],env=env,stdout=ef,stderr=subprocess.STDOUT)
(out/'pid').write_text(str(emu.pid))
try:
 assert wait(lambda:'127.0.0.1:54384' in elog.read_text(),20)
 if a.gui:
  subprocess.run(['/opt/homebrew/opt/openjdk/bin/javac','-d','build/agent','tests/xeij/SerialConsole.java'],check=True)
  cap=subprocess.Popen(['/opt/homebrew/opt/openjdk/bin/java','-Dserial.title=MC68060 75MHz - GNU sleep/time32/time64 diagnosis','-cp','build/agent','SerialConsole',str(port),str(run)],stdout=cf,stderr=subprocess.STDOUT)
 else:cap=subprocess.Popen(['python3','tests/xeij/mmu/serial-capture.py','--port',str(port)],stdout=cf,stderr=subprocess.STDOUT)
 assert wait(lambda:(run/'console.log').exists(),10)
 command('agent.cmd','power');assert wait(lambda:'MC68060 を起動します' in elog.read_text(),15)
 time.sleep(2)
 end=next(int(s.split()[0],16) for s in (r/'artifacts/System-mmu-debian-disk.map').read_text().splitlines() if s.endswith(' _end'))
 command('agent.cmd',f'linuxmmu {r}/artifacts/linux-mmu-debian-disk.bin {hex(end)} 8 {r}/artifacts/linux-stub.bin local128 {r}/artifacts/{root_name} @{r}/artifacts/sleep-options.txt')
 assert wait(lambda:b'MMU_STORAGE_DEBIAN_READY pid=1' in serial() and serial().endswith(b'# '),180)
 cases=[('after_IO',1794788621)] if a.load else [('before_date',None),('source_epoch',1794788621),('host_UTC','host')]
 for label,epoch in cases:
  if epoch=='host':epoch=int(time.time())
  if epoch is not None:shell(f'date -u -s @{epoch}; printf "DATE_{label}_RC=%s\\n" "$?"',f'DATE_{label}_RC=0'.encode())
  shell(f'date -u +%s; cat /proc/uptime; printf "CLOCK_{label}_DONE\\n"',f'CLOCK_{label}_DONE'.encode())
  if a.load:
   shell('time-probe32 clocks; time-probe64 clocks; printf "PRE_IO_CLOCKS_DONE\\n"',b'PRE_IO_CLOCKS_DONE')
   shell('dd if=/dev/sdb of=/dev/null bs=32768 count=1024; printf "READ_LOAD_RC=%s\\n" "$?"',b'READ_LOAD_RC=0',300)
  if a.probes:shell('time-probe32 clocks; time-probe64 clocks; printf "PROBE_CLOCKS_DONE\\n"',b'PROBE_CLOCKS_DONE')
  start=len(serial());command('serial.cmd','send '+f'printf "BEFORE_{label}\\n"; ( /usr/bin/sleep 1; printf "AFTER_{label}_RC=%s\\n" "$?" ) & p=$!; printf "STARTED_{label}_PID=%s\\n" "$p"')
  assert wait(lambda:re.search(rb'(?:^|\n)STARTED_'+label.encode()+rb'_PID=[0-9]+\r?\n',serial()[start:]) is not None,90)
  launched=time.monotonic();returned=wait(lambda:after_status(serial()[start:],label) is not None,15)
  result={'case':label,'set_epoch':epoch,'returned_within_host_deadline':returned,'host_deadline_seconds':15,'exit_status':after_status(serial()[start:],label),'observed_after_launch_wall_seconds':time.monotonic()-launched}
  print(json.dumps(result),flush=True);case_results.append(result)
  shell('for p in /proc/[0-9]*; do if read n 2>/dev/null < $p/comm && test "$n" = sleep; then echo SLEEP_TASK=$p; cat $p/status $p/wchan $p/syscall; fi; done; cat /proc/uptime; printf "TASKS_DONE\\n"',b'TASKS_DONE')
  shell('cat /proc/timer_list; printf "TIMERS_DONE\\n"',b'TIMERS_DONE')
 if a.probes and not a.load:
  for bits,mode in [(32,'libc-ns'),(64,'libc-ns'),(32,'libc-clock'),(64,'libc-clock'),(32,'raw32'),(32,'clock32'),(64,'raw64')]:
   tag=f'p{bits}_{mode}'.replace('-','_');start=len(serial())
   command('serial.cmd','send '+f'( time-probe{bits} {mode}; printf "AFTER_{tag}_RC=%s\\n" "$?" ) & p=$!; printf "STARTED_{tag}_PID=%s\\n" "$p"')
   assert wait(lambda:re.search(rb'(?:^|\n)STARTED_'+tag.encode()+rb'_PID=[0-9]+\r?\n',serial()[start:]) is not None,90)
   launched=time.monotonic();returned=wait(lambda:after_status(serial()[start:],tag) is not None,15)
   result={'case':tag,'returned_within_host_deadline':returned,'host_deadline_seconds':15,'exit_status':after_status(serial()[start:],tag),'observed_after_launch_wall_seconds':time.monotonic()-launched};case_results.append(result);print(json.dumps(result),flush=True)
 offset=elog.stat().st_size;command('agent.cmd','mmustatus\nstatus');assert wait(lambda:b'mappedBytes=134217728' in elog.read_bytes()[offset:],15)
 if a.gui:
  command('serial.cmd','shot '+str(out/'serial.png'));assert wait(lambda:(out/'serial.png').exists(),10)
 state=elog.read_bytes()[offset:]
 assert all(v in state for v in [b'mmuEnabled=true',b'mmuTCR=32768',b'CPU=9 MHz=75.0 FPU=6',b'RAM base=12582912 local=134217728'])
 (out/'serial.log').write_bytes(serial());(out/'state.log').write_bytes(state)
 result={'CPU':'MC68060','MHz':75,'base_MiB':12,'local_MiB':128,'input_sha256':initial,'cases':case_results,'derived_root_additions': ['time-probe32','time-probe64'] if a.probes else [],'conditions':'exact #59 kernel; original #59 RAM root plus only named probe additions when enabled; independent old #55 disk copies; no debootstrap/monitor; RAM-load after official power','no_UART_after_launch_during_deadline':True,'libc_probe_labels':'32=no TIME_BITS flag;64=explicit TIME_BITS64;both measured timespec16/time_t8 and identical ELF with these headers' if a.probes else None}
 (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
finally:
 try:
  if cap:command('serial.cmd','close');cap.wait(timeout=15);assert cap.returncode==0
 finally:
  command('agent.cmd','quit');emu.wait(timeout=15);assert emu.returncode==0;ef.close();cf.close()
 print('Owned capture/XEiJ closed normally exit0',flush=True)
for f in ['sleep-id0.hds','sleep-id1.hds']:assert hashlib.sha256((r/'artifacts'/f).read_bytes()).hexdigest()==initial[f]
