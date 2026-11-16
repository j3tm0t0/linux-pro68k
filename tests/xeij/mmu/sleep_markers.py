"""Parse actual background output, accepting an idle dash prompt prefix."""
import re

def after_status(data,label):
 match=re.search(rb'(?:^|\n)(?:# )?AFTER_'+re.escape(label.encode('ascii'))+rb'_RC=([0-9]+)\r?\n',data)
 return int(match.group(1)) if match else None

def after_returned(data,label):
 return after_status(data,label)==0
