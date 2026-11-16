"""Strict parser for every package/status row, including unwanted non-ii rows."""
def validate_states(data,packages):
 expected={(p['Package'],p['Architecture']):p['Version'] for p in packages}
 if len(expected)!=len(packages):raise ValueError('duplicate expected identity')
 actual={}
 for raw in data.splitlines():
  if not raw.startswith(b'DISK_STATE'):continue
  fields=raw.split(b'\t')
  if len(fields)!=5 or fields[0]!=b'DISK_STATE':raise ValueError('malformed state row')
  name,arch,version,status=[x.decode('ascii') for x in fields[1:]]
  key=(name,arch)
  if key in actual:raise ValueError('duplicate actual identity '+repr(key))
  actual[key]={'Package':name,'Architecture':arch,'Version':version,'Status':status}
 if set(actual)!=set(expected):raise ValueError('state identity set differs: '+repr(set(actual)^set(expected)))
 for key,row in actual.items():
  if row['Version']!=expected[key] or row['Status']!='ii ':raise ValueError('version/status differs: '+repr(row))
 return [actual[k] for k in sorted(actual)]
