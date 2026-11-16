#!/usr/bin/env python3
"""Replay Linux7.3.4 generic_swapfile_activate alignment over real debugfs data."""
from pathlib import Path
import argparse,re,json
p=argparse.ArgumentParser();p.add_argument('blockmap',type=Path);p.add_argument('kernel_log',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
physical=[];ranges=0
for line in a.blockmap.read_text().splitlines():
 fields=line.split()
 if len(fields) in (4,5) and all(x.isdigit() for x in fields):
  logical,start,length=int(fields[1]),int(fields[2]),int(fields[-1]);assert logical==len(physical),'logical hole or reordered extent'
  physical.extend(range(start,start+length));ranges+=1
assert len(physical)==65536
probe=pages=extents=0;last=None;low=10**20;high=0
while probe+4<=len(physical):
 first=physical[probe]
 if first%4 or any(physical[probe+i]!=first+i for i in range(4)):probe+=1;continue
 page=first//4
 if pages:low=min(low,page);high=max(high,page)
 if last is None or page!=last+1:extents+=1
 last=page;pages+=1;probe+=4
usable=(pages-1)*4;span=(1+high-low)*4
m=re.search(rb'Adding (\d+)k swap on /var/swap/pro68k.swap\..*extents:(\d+) across:(\d+)k',a.kernel_log.read_bytes());assert m
assert (usable,extents,span)==tuple(map(int,m.groups()))
result={'logical_data_blocks_1k':len(physical),'logical_holes':0,'data_extents':ranges,'kernel_algorithm':'Linux7.3.4 mm/page_io.c generic_swapfile_activate physical PAGE_SIZE alignment/continuity; excludes header page','page_bytes':4096,'mapped_pages_including_header':pages,'usable_swap_KiB':usable,'kernel_extents':extents,'physical_span_KiB':span,'matches_actual_kernel_message':True,'physical_span_is_not_allocated_file_size':True}
a.output.write_text(json.dumps(result,indent=2)+'\n');print('PASS no logical holes; derived usable capacity/extents/span exactly match kernel')
