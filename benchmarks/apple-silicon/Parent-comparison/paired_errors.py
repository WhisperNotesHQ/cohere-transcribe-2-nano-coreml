"""Reproduce paired error differences from per-clip counts. Requires numpy."""
from pathlib import Path
import sys,collections,itertools,hashlib,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paired import readcsv,writecsv
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
def paired_errors(rows,contrasts,n=10000):
 by_task=collections.defaultdict(dict)
 for x in rows:
  table=by_task[x['device'],x['group'],x['metric']]
  key=x['lang'],x['normalized_sha256'],x['id']
  assert x['arm']not in table.setdefault(key,{})
  table[key][x['arm']]=x
 for (device,group,metric),lookup in sorted(by_task.items()):
  keys=sorted(lookup)
  arms=sorted(lookup[keys[0]])
  assert all(sorted(lookup[k])==arms for k in keys)
  # Sample normalized sentences within each language. If a text has multiple
  # recordings, the recordings enter and leave the sample as a single cluster.
  clusters=collections.defaultdict(list)
  for (lang,h,k) in keys:
   entry=lookup[lang,h,k]
   assert len({int(v['ref_units'])for v in entry.values()})==1
   clusters[lang,h].append([int(entry[arms[0]]['ref_units'])]+[int(entry[a]['edits']) for a in arms])
  cols=1+len(arms)
  sample=np.zeros((n,cols),dtype=np.int64)
  total=np.zeros((cols,),dtype=np.int64)
  for lang in sorted({k[0] for k in clusters}):
   mat=np.array([np.sum(clusters[k],axis=0) for k in sorted(clusters) if k[0]==lang],dtype=np.int64)
   # Reset for each stratum. Reordering devices, arms or data never changes the draws.
   seed=int.from_bytes(hashlib.sha256(('WN-v1/'+group+'/'+metric+'/'+lang).encode()).digest()[:8],'big')
   rng=np.random.Generator(np.random.PCG64(seed))
   total+=mat.sum(axis=0)
   for lo in range(0,n,512):
    m=min(n-lo,512)
    idx=rng.integers(0,len(mat),size=(m,len(mat)))
    sample[lo:lo+m]+=mat[idx].sum(axis=1)
  assert np.all(sample[:,0]>0)
  for c in contrasts:
   a,b=c
   if a not in arms or b not in arms:continue
   i,j=arms.index(a)+1,arms.index(b)+1
   dif=[int(lookup[k][b]['edits'])-int(lookup[k][a]['edits']) for k in keys]
   delta=int(total[j]-total[i]);assert delta==sum(dif)
   boot=(sample[:,j]-sample[:,i])*100./sample[:,0]
   left,right=np.percentile(boot,[2.5,97.5])
   yield dict(device=device,group=group,metric=metric,reference=a,arm=b,clips=len(keys),clusters=len(clusters),reference_units=int(total[0]),
      baseline_edits=int(total[i]),candidate_edits=int(total[j]),edit_delta=delta,
      lower=sum(x<0 for x in dif),equal=sum(x==0 for x in dif),higher=sum(x>0 for x in dif),
      delta_pp=100.*delta/int(total[0]),lo_pp=float(left),hi_pp=float(right),replicates=n)
if __name__=='__main__':
 folder=Path(sys.argv[1])
 writecsv(folder/'paired-errors.csv',paired_errors(readcsv(folder/'scores.csv'),sys.argv[2:]))
