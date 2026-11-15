#!/usr/bin/env python3
"""Headless TCP serial capture, using the serial.cmd send protocol.

Use a dedicated emulator/port. It never synthesizes terminal images.
"""
import pathlib,socket,time,threading,sys
port=int(sys.argv[1]);run=pathlib.Path(sys.argv[2]);run.mkdir(parents=True,exist_ok=True)
sock=socket.create_connection(('127.0.0.1',port),10)
sock.settimeout(None)
def commands():
 p=run/'serial.cmd'
 while True:
  time.sleep(.1)
  if not p.exists():continue
  lines=p.read_text().splitlines();p.unlink()
  for line in lines:
   if line=='quit':
    sock.shutdown(socket.SHUT_RDWR);return
   if not line.startswith('send '):raise ValueError('headless capture supports send or quit')
   for b in (line[5:]+'\r').encode('ascii'):
    sock.sendall(bytes([b]));time.sleep(.15)
threading.Thread(target=commands,daemon=True).start()
try:
 with (run/'console.log').open('ab' if '--append' in sys.argv else 'wb') as f:
  while True:
   data=sock.recv(8192)
   if not data:break
   f.write(data);f.flush();sys.stdout.buffer.write(data);sys.stdout.buffer.flush()
finally:sock.close()
