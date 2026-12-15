"""Aggregate the 33 fixed-window diagnostic workload from retired process measurements."""
from collections import defaultdict
from pathlib import Path
import csv,sys,statistics as st,math
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from paired import describe,readcsv,writecsv
def estimates(folder):
 table=defaultdict(dict)
 for row in readcsv(folder/'process.csv'):
  key=(int(row['block']),row['arm'])
  assert key not in table[row['device']]
  table[row['device']][key]=row
 windows=readcsv(folder/'windows.csv')
 byprocess=defaultdict(list)
 ids={}
 for x in windows:
  dev,a,j,k=x['device'],x['arm'],int(x['block']),int(x['idx'])
  byprocess[dev,j,a].append(x)
  assert int(x['tokens'])>0 and int(x['words'])>0
  sig=(x['pcm_sha256'],x['frames'])
  assert ids.setdefault(k,sig)==sig and float(x['wall_ms'])>0
 assert len(ids)==33 and sum(int(t[1])for t in ids.values())==14447120
 assert len(windows)==sum(len(items)for items in table.values())*33
 for device,t in table.items():
  phone=device=='A14'
  arms='AT' if phone else 'ABGT'
  assert len(t)==len(arms)*8
  for j,pattern in enumerate('01 10 10 01 10 01 01 10'.split() if phone else '0132 1203 2310 3021 3021 2310 1203 0132'.split()):
   for pos,c in enumerate(pattern):
    arm=arms[int(c)];entry=t[j,arm]
    assert int(entry['position'])==pos
    part=byprocess[device,j,arm]
    assert [int(q['idx'])for q in part]==list(range(33))
    for k in ['wall_ms','cpu_ms','align_ms']:
     assert math.isclose(sum(float(x[k])for x in part),float(entry[k]),abs_tol=2e-5)
  for contrast in ['AT'] if phone else ['AB','AG','AT','BG','BT','GT']:
   a,b=contrast
   first=[int(t[i,a]['position'])<int(t[i,b]['position']) for i in range(8)]
   for metric in ['wall_ms','cpu_ms','align_ms','peak_MiB','first_window_ms','tail_32_ms']:
    x,y=([float(t[i,k][metric])for i in range(8)]for k in [a,b])
    yield dict(device=device,reference=a,arm=b,metric=metric,**describe(x,y,first))
if __name__=='__main__':
 for v in estimates(here):
  if v['metric']=='wall_ms':print(v['device'],v['reference']+v['arm'],round(v['relative_saving_pct'],2),v['wins'])
