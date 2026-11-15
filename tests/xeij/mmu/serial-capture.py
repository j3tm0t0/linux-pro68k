#!/usr/bin/env python3
"""Headless TCP serial capture; supports existing serial.cmd 'send ...' input."""
from pathlib import Path
class CaptureClosed(Exception):pass
import argparse,socket,time,select
p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=54373);p.add_argument('--directory',type=Path,default=Path('build/xeij'));p.add_argument('--delay',type=float,default=.15);a=p.parse_args()
a.directory.mkdir(parents=True,exist_ok=True)
s=socket.create_connection(('127.0.0.1',a.port),10)
with (a.directory/'console.log').open('ab',buffering=0) as log:
 def receive(timeout):
  if select.select([s],[],[],timeout)[0]:
   data=s.recv(65536)
   if not data:raise EOFError('serial socket closed')
   log.write(data)
 try:
  while True:
   receive(.1)
   cmd=a.directory/'serial.cmd'
   if not cmd.exists():continue
   lines=cmd.read_text().splitlines();cmd.unlink()
   for line in lines:
    if line=='close':raise CaptureClosed()
    if not line.startswith('send '):raise ValueError('headless capture supports send only: '+line)
    for ch in (line[5:]+'\r').encode('ascii'):
     s.sendall(bytes([ch]));deadline=time.monotonic()+a.delay
     while time.monotonic()<deadline:receive(max(0,deadline-time.monotonic()))
 except (EOFError,CaptureClosed):pass
 finally:s.close()
