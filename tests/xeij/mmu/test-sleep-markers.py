#!/usr/bin/env python3
"""Regression for the observed '# AFTER' false negative; reject echoed input."""
from pathlib import Path
from sleep_markers import after_returned,after_status
r=Path(__file__).resolve().parents[3];data=(r/'logs/mmu-sleep/initial-parser-serial.log').read_bytes()
for label in ['before_date','source_epoch','host_UTC']:
 marker=b'# AFTER_'+label.encode()+b'_RC=0\r\n';assert marker in data
 assert after_returned(marker,label) and after_status(marker,label)==0
 assert not after_returned(b'# printf "AFTER_'+label.encode()+b'_RC=%s\\n" "$?"\r\n',label)
 assert not after_returned(marker.replace(b'_RC=0',b'_RC=1'),label)
 assert after_status(marker.replace(b'_RC=0',b'_RC=1'),label)==1
 assert not after_returned(marker,label+'_other')
print('PASS actual prompt-prefixed results; echoed command/nonzero/unrelated case rejected')
