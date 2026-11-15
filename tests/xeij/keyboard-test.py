#!/usr/bin/env python3
"""Exercise actual XEiJ keyboard -> MFP -> Linux VT, never inject guest input."""
import pathlib,time,os,sys,re
root=pathlib.Path(__file__).resolve().parents[2]
run=root/'build/xeij'
prefix=os.environ.get('PRO68K_TEST_PREFIX','console-640')
letters={c:s for c,s in zip('qwertyuiopasdfghjklzxcvbnm',list(range(0x11,0x1b))+list(range(0x1e,0x27))+list(range(0x2a,0x31)))}
plain={**letters, **{str(n):n+1 for n in range(1,10)},'0':0x0b,' ':0x35,'-':0x0c,'/':0x33,'.':0x32,';':0x27,'=':0x0d,'\n':0x1d}
shift={'$':0x05,'_':0x0c,'>':0x32,':':0x27,'"':0x28}
def command(text):
 p=run/'agent.cmd'
 while p.exists():time.sleep(.01)
 tmp=p.with_suffix('.tmp');tmp.write_text(text+'\n');tmp.replace(p)
 while p.exists():time.sleep(.01)
 time.sleep(.02)
def down(scan):command(f'keydown {scan}')
def up(scan):command(f'keyup {scan}')
def tap(scan):command(f'keytap {scan}');time.sleep(.08)
def type_text(text):
 for c in text:
  modified=c.isupper() or c in shift
  if modified:down(0x70)
  tap(shift[c] if c in shift else plain[c.lower()])
  if modified:up(0x70)
def shot(name):command(f'shot {root}/build/{name}.png')
def size(rows,cols):
 offset=(run/'console.log').stat().st_size
 type_text('stty size > /dev/ttyX0\n')
 end=time.monotonic()+15
 while time.monotonic()<end:
  if re.search(rb'(?m)^'+str(rows).encode()+b' '+str(cols).encode()+rb'\r?$',(run/'console.log').read_bytes()[offset:]):return
  time.sleep(.2)
 raise AssertionError(f'expected terminal size {rows} {cols}')
if __name__=='__main__':
 offset=(run/'console.log').stat().st_size
 if '--no-boot' not in sys.argv: command('power' if '--media' in sys.argv else f'boot {root}/artifacts/linux.bin 0x100000')
 deadline=time.monotonic()+150
 while '--no-boot' not in sys.argv and b'pro68k: starting tty1-tty3 and ttyX0 shells' not in (run/'console.log').read_bytes()[offset:]:
  if time.monotonic()>deadline:raise SystemExit('init timeout')
  time.sleep(.5)
 time.sleep(12)
 type_text('uname -a > /dev/ttyX0\n')
 time.sleep(8)
 type_text('echo LOCAL_KEYBOARD_OK > /dev/ttyX0\n')
 time.sleep(8)
 assert b'LOCAL_KEYBOARD_OK' in (run/'console.log').read_bytes()[offset:], 'keyboard -> local shell -> serial marker missing'
 size(53 if '1024' in prefix else 30,128 if '1024' in prefix else 80)
 shot(prefix+'-8x16')
 down(0x72);tap(0x46);up(0x72);time.sleep(3);size(26 if '1024' in prefix else 15,64 if '1024' in prefix else 40);shot(prefix+'-16x32')
 down(0x72);tap(0x42);tap(0x42);up(0x72);time.sleep(3);size(106 if '1024' in prefix else 60,128 if '1024' in prefix else 80);shot(prefix+'-8x8')
 # A consumed +/- chord must not leave characters pending at the shell.
 type_text('echo SHORTCUT_CLEAN > /dev/ttyX0\n')
 time.sleep(8)
 assert b'SHORTCUT_CLEAN' in (run/'console.log').read_bytes()[offset:], 'shortcut leaked into shell'
 # Distinct shell variables prove that switching selects independent VTs.
 type_text('v=one\n')
 for scan,value in [(0x64,'two'),(0x65,'three')]:
  down(0x72);tap(scan);up(0x72);time.sleep(3)
  type_text('v='+value+'\n')
  type_text('echo VT_'+value.upper()+'_$v > /dev/ttyX0\n')
  time.sleep(5)
  assert ('VT_'+value.upper()+'_'+value).encode() in (run/'console.log').read_bytes()[offset:]
  shot(prefix+'-tty'+('2' if scan==0x64 else '3'))
 down(0x72);tap(0x63);up(0x72);time.sleep(3)
 type_text('echo VT_ONE_$v > /dev/ttyX0\n')
 time.sleep(5)
 assert b'VT_ONE_one' in (run/'console.log').read_bytes()[offset:]
 # tty1's small font survives a round trip through other VTs.
 size(106 if '1024' in prefix else 60,128 if '1024' in prefix else 80)
 print('PASS: local keyboard, fonts and terminal sizes, shortcut consumption, three independent VTs')
