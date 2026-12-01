#!/usr/bin/env python3
"""Boot media on pix68k as a 68060 75 MHz with 12 MiB + 128 MiB local RAM.
Usage: pix060.py CASE FRAMES PORT MEDIA_PREFIX [COMMAND]
Media are artifacts/pix030/<prefix>-id0.hds and -id1.hds (written back).
PIX68K_BIN picks another pix68k binary; PIX68K_MACHINE replaces the machine
options (for example "--cpu 68030 --ram 12 --high-mem 0 --local-mem 0"); PIX68K_TS6BGA=1 adds a TS-6BGA at
$EE0000 and saves its screen as ts6bga.ppm.
Output goes to build/pix030/CASE: serial.log, serial.ts (host seconds),
emulator.log, command.txt and the final screen actual.ppm. COMMAND is typed
at the first shell prompt, one byte every 0.02 s host time."""
import os,socket,subprocess,sys,time
from pathlib import Path
r=Path(__file__).resolve().parents[2]
case,frames,port,prefix=sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4]
command=(sys.argv[5]+'\r').encode() if len(sys.argv)>5 else None
out=r/'build/pix030'/case; out.mkdir(); (out/'states').mkdir(); cfg=out/'pix68k.cfg'; cfg.open('x').write('#\n')
media=[r/'artifacts/pix030'/(prefix+'-id%d.hds'%i) for i in (0,1)]
cmd=[os.environ.get('PIX68K_BIN',str(r/'build/pix030/pix68k-candidate-final')),*os.environ.get('PIX68K_MACHINE','--cpu 68060 --clock 75 --ram 12 --high-mem 0 --local-mem 128').split(),
 '--rs232c','tcp:%d'%port,'--frames',frames,'--no-wait','--no-audio','--write-back','--config',str(cfg),'--sram',str(out/'sram.dat'),
 '--state-dir',str(out/'states'),'--ipl',str(r/'artifacts/mame-roms/x68030/iplrom30.dat'),'-r',str(r/'build/pix030/roms'),
 '--sc','0',str(media[0]),'--sc','1',str(media[1]),'--screenshot',str(out/'actual.ppm')]+(['--ts6bga','1','--ts6bga-screenshot',str(out/'ts6bga.ppm')] if os.environ.get('PIX68K_TS6BGA') else [])
(out/'command.txt').open('x').write(' '.join(cmd)+'\n')
log=(out/'emulator.log').open('x'); wire=(out/'serial.log').open('xb'); ts=(out/'serial.ts').open('x')
p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,SDL_VIDEODRIVER='dummy',SDL_AUDIODRIVER='dummy'))
t0=time.monotonic(); c=None; got=b''; sent=command is None
while p.poll() is None:
  if c is None:
    try: c=socket.create_connection(('127.0.0.1',port),.1); c.settimeout(.1)
    except OSError: time.sleep(.01); continue
  try:
    d=c.recv(65536)
    if d: wire.write(d); wire.flush(); got+=d; ts.write('%.3f %r\n'%(time.monotonic()-t0,d[-80:])); ts.flush()
  except socket.timeout: pass
  if not sent and got.rstrip().endswith(b'#'):
    sent=True
    for ch in command: c.send(bytes([ch])); time.sleep(.02)
print('host %.1f rc %d'%(time.monotonic()-t0,p.wait()))
