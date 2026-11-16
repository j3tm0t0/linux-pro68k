#!/usr/bin/env python3
"""Independently check actual pressure UART counters and complete data coverage."""
from pathlib import Path
import argparse,re,json
p=argparse.ArgumentParser();p.add_argument('serial',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args();text=a.serial.read_bytes()
def record(prefix):
 lines=[line.decode('ascii') for line in text.splitlines() if line.startswith(prefix.encode())]
 assert len(lines)==1,(prefix,len(lines))
 return dict(token.split('=',1) for token in lines[0].split() if '=' in token)
begin=record('SWAP_PRESSURE_BEGIN ');base=record('SWAP_SAMPLE phase=before ');pre=record('SWAP_SAMPLE phase=before_readback ');post=record('SWAP_SAMPLE phase=after_readback_before_free ');passed=record('SWAP_PRESSURE_PASS ')
for item in [base,pre,post,passed]:assert item['pid']==begin['pid']
size=int(pre['bytes']);chunks=int(pre['chunks']);page=int(begin['page_bytes'])
assert size==chunks*int(begin['chunk_bytes']) and 0<chunks<=int(begin['max_chunks'])
assert int(post['bytes'])==size and int(passed['bytes'])==size and int(passed['verified_words'])*4==size
assert int(pre['VmSwap_kB'])>=8192
out=int(pre['pswpout'])-int(base['pswpout']);inside=int(post['pswpin'])-int(pre['pswpin'])
assert out>0 and inside>0 and out==int(passed['pswpout_before_readback']) and inside==int(passed['pswpin_during_readback'])
assert b'SWAP_DATA_MISMATCH' not in text and not re.search(rb'Out of memory|oom-kill|Killed process',text)
active=[line for line in text.splitlines() if line.startswith(b'SWAP_ACTIVE ')];assert len(active)==1 and active[0].split()[1:3]==[b'/var/swap/pro68k.swap',b'file']
assert b'SWAP_PRESSURE_EXIT rc=0 reason=all_words_match_and_disk_swapin' in text and b'PROBE_RC=0\r\n' in text
assert b'SWAPOFF_RC=0\r\n' in text and b'ROOT_RO_RC=0\r\n' in text and re.search(rb'(?m)^/[^ ]+ / ext2 ro,',text)
result={'verified':True,'pid':int(begin['pid']),'anonymous_bytes':size,'verified_words':int(passed['verified_words']),'page_bytes':page,'private_VmSwap_before_readback_KiB':int(pre['VmSwap_kB']),'pswpout_before_readback_pages':out,'pswpin_during_readback_before_free_pages':inside,'swapout_bytes_before_readback':out*page,'swapin_bytes_during_readback':inside*page,'only_active_backend':'/var/swap/pro68k.swap (file)','allocation_stall_seconds':[int(x) for x in re.findall(rb'page allocation stall for (\d+) secs',text)],'OOM_kill_observed':False,'swapoff_then_root_RO':True,'allocation_sample_maxVmSwap_KiB':int(passed['peak_VmSwap_kB'])}
a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
