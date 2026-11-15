#!/usr/bin/env python3
"""Connect before boot so early console bytes cannot be lost."""
import socket,time,pathlib,sys,os
root=pathlib.Path(__file__).resolve().parents[2]
s=socket.create_connection(('127.0.0.1',int(os.environ.get('PRO68K_SERIAL_PORT','54369'))),5);s.settimeout(1)
cmd=root/'build/xeij/agent.cmd'
tmp=cmd.with_suffix('.tmp');tmp.write_text(f'boot {root}/artifacts/linux.bin 0x100000\n');tmp.replace(cmd)
end=time.monotonic()+float(sys.argv[1] if len(sys.argv)>1 else 25)
with (root/'build/serial.log').open('wb') as log:
 while time.monotonic()<end:
  try:d=s.recv(8192)
  except socket.timeout:continue
  if not d:break
  log.write(d);log.flush();sys.stdout.buffer.write(d);sys.stdout.buffer.flush()
