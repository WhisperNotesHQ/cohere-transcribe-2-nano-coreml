"""Recompute the descriptive, unbalanced pilot with no waveform or transcript access."""
import csv,math
from collections import Counter
def read(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def check(root):
 key=lambda x:(x['suite'],x['iteration'],x['arm'])
 raw=read(root/'mobile-attempts.csv')
 included=[x for x in raw if x['measured']=='1']
 assert all((x['state']=='complete' and x['final_thermal']=='0')if x['measured']=='1'else x['state']=='thermal'for x in raw)
 assert len(included)==len(set(map(key,included)))==20
 samples=read(root/'mobile-samples.csv')
 proc=read(root/'mobile-process.csv')
 report=read(root/'pilot24.csv')
 assert Counter(map(key,included))==Counter(map(key,proc))==Counter(map(key,report))
 def index(rows):
  return {key(row):row for row in rows}
 processes=index(proc)
 for v in report:
  a=processes[key(v)]
  b=processes[(v['suite'],v['iteration'],'A')]
  def rows(q):
   values=[r for r in samples if key(r)==key(q)]
   assert len(values)==int(q['n'])
   lookup={(r['id'],r['frames']):r for r in values}
   assert len(lookup)==len(values)
   return lookup
  x=rows(a)
  y=rows(b)
  assert set(x)==set(y)
  assert int(v['rows'])==len(x)
  for field,name in [('flag','flagged'),('fallback','retry')]:
   assert int(v[field])==int(a[name])
  for field in ['run_ms','first_ms','cpu_ms','load_ms','peak_MiB','missing','empty']:
   assert v[field]==a[field]
  assert math.isclose(float(v['saving']),100*(1-float(a['run_ms'])/float(b['run_ms'])),abs_tol=1e-9)
  for field in ['ids','text','ctc','labels','times']:
   assert int(v[field])==sum(x[k][field]!=y[k][field]for k in x)
  if a['suite']!='pack8':
   assert math.isclose(float(v['run_ms']),sum(float(q['latency_ms'])for q in x.values()),abs_tol=1e-7)
  assert all(x[k]['pcm']==y[k]['pcm']for k in x)
 print(len(proc),'pilot processes,',len(samples),'sample records,',len(raw)-len(proc),'environmental exclusions verified')
