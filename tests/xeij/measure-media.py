#!/usr/bin/env python3
"""Start an XEiJ instance launched with -onatstartup=off and time its boot."""
import pathlib,sys,time,re,json
root=pathlib.Path(__file__).resolve().parents[2]
route=sys.argv[1];console=root/sys.argv[2];emu=root/sys.argv[3]
log=console/'console.log';offset=log.stat().st_size;start=time.monotonic();events={}
cmd=root/'build/xeij/agent.cmd';tmp=cmd.with_suffix('.tmp');tmp.write_text('power\n');tmp.replace(cmd)
while time.monotonic()-start<180:
 data=log.read_bytes()[offset:]
 # LOADLINU.X was named LOADLIN.X before #84; accept both loader messages.
 for tokens,key in [((b'LIN START',b'LINU START'),'loader_start'),((b'LOADLIN ENTER LINUX',b'LOADLINU ENTER LINUX'),'handover_message')]:
  if any(t in data for t in tokens) and key not in events:events[key]=time.monotonic()-start
 if data.endswith(b'~ # ') or data.endswith(b'/ # '):break
 if data.endswith(b'!'):raise SystemExit('fatal exception')
 time.sleep(.05)
else:raise SystemExit('media boot timeout')
wall=time.monotonic()-start;tmp.write_text('time\n');tmp.replace(cmd);deadline=time.monotonic()+3
while time.monotonic()<deadline:
 text=emu.read_text();powers=list(re.finditer(r'POWER emulated_ps=(\d+)',text));times=list(re.finditer(r'TIME emulated_ps=(\d+) MHz=([\d.]+) MPU=(\d+)',text))
 if powers and times and times[-1].start()>powers[-1].start():break
 time.sleep(.05)
else:raise SystemExit('missing emulator timestamps')
p,t=powers[-1],times[-1]
result={'route':route,'power_to_prompt_wall_seconds':wall,'power_to_prompt_emulated_seconds':(int(t[1])-int(p[1]))/1e12,'MHz':float(t[2]),'MPU':int(t[3]),'baud':78125,'samples':1,'sampling':'100 ms agent command polling; 50 ms log polling; approximate','host_event_seconds':events}
if 'loader_start' in events:result['loader_message_to_prompt_wall_seconds']=wall-events['loader_start']
if 'handover_message' in events:result['handover_message_to_prompt_wall_seconds']=wall-events['handover_message']
(root/f'build/{route}-boot-time.json').write_text(json.dumps(result,indent=2)+'\n');(root/f'build/{route}-boot.log').write_bytes(data)
print(json.dumps(result,indent=2))
