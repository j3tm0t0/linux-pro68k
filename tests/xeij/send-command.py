#!/usr/bin/env python3
"""Send one command and wait for the next shell prompt (no pipelined input)."""
import pathlib,sys,time,os
root=pathlib.Path(__file__).resolve().parents[2];log=root/pathlib.Path(os.environ.get('PRO68K_CONSOLE_DIR','build/xeij'))/'console.log';cmd=root/pathlib.Path(os.environ.get('PRO68K_CONSOLE_DIR','build/xeij'))/'serial.cmd'
offset=log.stat().st_size
value='send '+' '.join(sys.argv[1:])+'\n';tmp=cmd.with_suffix('.tmp');tmp.write_text(value);tmp.replace(cmd)
end=time.monotonic()+45
while time.monotonic()<end:
 data=log.read_bytes()[offset:]
 if data.endswith(b'~ # ') or data.endswith(b'/ # '):
  sys.stdout.buffer.write(data);sys.exit(0)
 if data.endswith(b'!'):raise SystemExit('fatal exception')
 time.sleep(.1)
raise SystemExit('timeout waiting for prompt')
