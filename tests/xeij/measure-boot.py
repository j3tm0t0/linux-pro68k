#!/usr/bin/env python3
"""Measure debugger-entry -> prompt; media-loading time is explicitly excluded."""
import pathlib,time,json,re,sys
root=pathlib.Path(__file__).resolve().parents[2];run=root/'build/xeij';log=run/'console.log';agentlog=root/'build/xeij.log'
offset=log.stat().st_size;start=time.monotonic()
cmd=run/'agent.cmd';tmp=cmd.with_suffix('.tmp');tmp.write_text(f'boot {root}/artifacts/linux.bin 0x100000\n');tmp.replace(cmd)
while time.monotonic()-start<120:
 data=log.read_bytes()[offset:]
 if data.endswith(b'~ # ') or data.endswith(b'/ # '):break
 if data.endswith(b'!'):raise SystemExit('kernel/userspace fault')
 time.sleep(.05)
else:raise SystemExit('prompt timeout')
wall=time.monotonic()-start;tmp.write_text('time\n');tmp.replace(cmd)
# Agent commands are handled every 100 ms. Do not label this a cycle-exact benchmark.
end=time.monotonic()+3
while time.monotonic()<end:
 text=agentlog.read_text();boots=list(re.finditer(r'BOOT .*emulated_ps=(\d+) MHz=([\d.]+) MPU=(\d+)',text))
 times=list(re.finditer(r'TIME emulated_ps=(\d+) MHz=([\d.]+) MPU=(\d+)',text))
 if boots and times and times[-1].start()>boots[-1].start():
  b,t=boots[-1],times[-1];result={'route':'debugger RAM load; media loading excluded','wall_seconds':wall,'emulated_seconds':(int(t[1])-int(b[1]))/1e12,'MHz':float(b[2]),'MPU':int(b[3]),'sampling':'100 ms agent command polling; approximate','baud':78125};break
 time.sleep(.05)
else:raise SystemExit('missing emulator timestamps')
(root/'build/debugger-boot-time.json').write_text(json.dumps(result,indent=2)+'\n')
(root/'build/debugger-boot.log').write_bytes(data)
print(json.dumps(result,indent=2))
