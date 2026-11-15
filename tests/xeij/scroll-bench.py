#!/usr/bin/env python3
"""Wall-time between guest serial markers around 200 locally rendered lines."""
import pathlib,time,threading,json,sys
from importlib.machinery import SourceFileLoader
k=SourceFileLoader('keyboard_test',str(pathlib.Path(__file__).with_name('keyboard-test.py'))).load_module()
log=k.run/'console.log';offset=log.stat().st_size;seen={};done=threading.Event()
def monitor():
 end=time.monotonic()+180
 while time.monotonic()<end and not done.is_set():
  data=log.read_bytes()[offset:]
  for mark in (b'BENCH_START',b'BENCH_END'):
   if mark in data and mark.decode() not in seen:seen[mark.decode()]=time.monotonic()
  if 'BENCH_END' in seen:return
  time.sleep(.02)
t=threading.Thread(target=monitor);t.start()
k.down(0x72);k.tap(0x46);k.up(0x72);time.sleep(3) # previous test ends at 8x8 -> 8x16
k.type_text('echo BENCH_START > /dev/ttyX0; seq 1 200; echo BENCH_END > /dev/ttyX0\n')
t.join();done.set()
assert len(seen)==2,seen
result={'wall_seconds':seen['BENCH_END']-seen['BENCH_START'],'lines':200,'font':'8x16','mode':18,'clock_MHz':24,'route':'local VT output; guest serial marker interval; 20 ms host sampling'}
out=k.root/'build'/('scroll-'+(sys.argv[1] if len(sys.argv)>1 else 'baseline')+'.json');out.write_text(json.dumps(result,indent=2)+'\n');print(out.read_text())
