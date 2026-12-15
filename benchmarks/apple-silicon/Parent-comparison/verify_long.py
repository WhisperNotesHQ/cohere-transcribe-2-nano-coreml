"""Check retained measurements, fixed windows and separately machine-aligned timings."""
from pathlib import Path
import sys,collections,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paired import readcsv
from quality import describe_timing
from long.stats_mobile import estimates
def machine_rows(d):
 data=collections.defaultdict(list)
 for r in readcsv(d/'machine-intervals.csv'):
  data[r['device'],r['arm'],r['output_sha256']].append(r)
 for (dev,a,key),values in data.items():
  yield dict(device=dev,arm=a,output_sha256=key,**describe_timing(values))
def check(d,equal,devices=('M5','A14')):
 proc=readcsv(d/'process.csv')
 windows=readcsv(d/'windows.csv')
 attempts=readcsv(d/'attempts.csv')
 manifest=readcsv(d/'long_windows.csv')
 seen=collections.Counter()
 groups=collections.defaultdict(list)
 for row in windows:
  item=manifest[int(row['idx'])]
  assert item['frames']==row['frames']and item['pcm_sha256']==row['pcm_sha256']
  groups[row['device'],row['arm'],row['block']].append(row)
 assert len(manifest)==33 and sum(int(k['frames'])for k in manifest)==14447120
 for r in proc:
  part=groups.pop((r['device'],r['arm'],r['block']))
  assert math.isclose(float(r['first_window_ms']),float(part[0]['wall_ms']),abs_tol=1e-6)
  assert math.isclose(float(r['tail_32_ms']),sum(float(k['wall_ms'])for k in part[1:]),abs_tol=1e-6)
  assert sum(int(t['words'])for t in part)==int(r['words'])
  assert len(r['output_sha256'])==64 and int(r['ref_units'])>0
  seen[r['device'],r['arm']]+=1
 assert not groups and seen==collections.Counter({(dev,a):8 for dev in devices for a in ('AT' if dev=='A14'else 'ABGT')})
 assert collections.Counter((r['device'],r['arm'])for r in attempts if r['state']=='scored')==seen
 equal(readcsv(d/'contrasts.csv'),list(estimates(d)),'long paired effects')
 data=collections.defaultdict(list)
 tag=lambda r:(r['device'],r['arm'],r['output_sha256'])
 for r in readcsv(d/'machine-intervals.csv'):
  k=tag(r)
  assert int(r['ref_index'])==len(data[k])
  assert 0<=int(r['valid'])<=int(r['exact'])<=1
  if int(r['valid']):
   assert 0<=float(r['iou'])<=1
   assert all(math.isfinite(float(r[s])) for s in ('start_delta_ms','end_delta_ms'))
  data[k].append(r)
 assert set(data)=={tag(r)for r in proc}
 out=[]
 a=readcsv(d/'machine-aligned.csv')
 for row in a:
  vals=data.pop(tag(row))
  assert len(vals)==2683
  out.append(dict(device=row['device'],arm=row['arm'],output_sha256=row['output_sha256'],**describe_timing(vals)))
 assert not data
 equal(a,out,'machine reference boundary estimates')
 print('verified',len(windows),'retained window observations')

