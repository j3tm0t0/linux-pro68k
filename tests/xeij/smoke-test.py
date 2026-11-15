#!/usr/bin/env python3
"""Exercise real BusyBox applets over the paced TCP serial terminal."""
import pathlib,subprocess,sys,time,json
root=pathlib.Path(__file__).resolve().parents[2]
steps=[('uname -a',['7.3.4','m68k']),('mount -t proc proc /proc',[]),('cat /proc/cpuinfo',['MC68000','MMU:\t\tnone','FPU:\t\tnone']),('head -8 /proc/meminfo',['MemTotal:','MemFree:']),('echo PRO68K_FILE_OK > /tmp/pro68k.txt',[]),('cat /tmp/pro68k.txt',['\nPRO68K_FILE_OK\n'])]
results=[]
for command,expected in steps:
 start=time.monotonic();r=subprocess.run([sys.executable,str(root/'tests/xeij/send-command.py'),command],capture_output=True,text=True,timeout=50)
 output=r.stdout.replace('\r','');sys.stdout.write(output);sys.stdout.flush()
 if r.returncode or any(token not in output for token in expected) or any(token in output for token in ["can't execute",'not found','failed:','invalid option']):
  raise SystemExit('Smoke failed: '+command+'\n'+r.stderr)
 results.append({'command':command,'passed':True,'wall_seconds_including_input_pacing':time.monotonic()-start})
(root/'build/serial-smoke.json').write_text(json.dumps(results,indent=2)+'\n')
