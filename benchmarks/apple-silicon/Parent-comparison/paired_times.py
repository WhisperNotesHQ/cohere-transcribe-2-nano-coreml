"""Differences on the same word IDs. CIs condition on the two recorded speakers."""
import sys,hashlib,math,os,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paired import writecsv,readcsv
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
def paired_times(rows,core='ABGT',n=10000):
 # One draw per utterance with all of its words kept together. Speakers
 # are fixed strata; two speakers do not support speaker-population claims.
 tables=collections.defaultdict(dict)
 for x in rows:
  if x['arm']not in core:continue
  index=x['clip'],int(x['ref_index'])
  values=tables[x['device'],x['arm']+'/'+x['kind']]
  assert index not in values
  values[index]=x
 for device in sorted({dev for dev,method in tables}):
  methods=[k+'/'+s for k in core for s in ('refined','ctc')]
  common=set.intersection(*[{key for key,v in tables[device,k].items() if int(v['valid'])}for k in methods])
  total=set(tables[device,methods[0]])
  assert all(total==set(tables[device,m])for m in methods)
  assert len(total)==2619
  idx={key:i for i,key in enumerate(sorted({clip for clip,j in total}))}
  m=len(methods);p=3
  design=np.zeros((len(idx),1+p*m),dtype=np.float64)
  for key in sorted(common):
   i=idx[key[0]];design[i,0]+=1
   for j,method in enumerate(methods):
    v=tables[device,method][key]
    a,b=abs(float(v['start_delta_ms'])),abs(float(v['end_delta_ms']))
    design[i,1+j*p:1+(j+1)*p]+=[(a+b)/2,100.*(max(a,b)<=50),100.*(max(a,b)<=100)]
  results=np.zeros((n,design.shape[1]))
  for speaker in ('F','M'):
   group=design[[j for clip,j in idx.items()if clip[0]==speaker]]
   seed=int.from_bytes(hashlib.sha256(('WN-v1/MF/'+speaker).encode()).digest()[:8],'big')
   rng=np.random.Generator(np.random.PCG64(seed))
   for s in range(0,n,256):
    length=min(256,n-s)
    # Draw all reference utterances, including any with zero common hits.
    ix=rng.integers(0,len(group),size=(length,len(group)))
    # Use integer multiplicities to limit temporary buffers.
    mult=np.stack([np.bincount(z,minlength=len(group))for z in ix])
    results[s:s+length]+=np.einsum('ij,jk->ik',mult,group,optimize=False)
  base=design.sum(axis=0)
  assert np.isfinite(results).all() and np.all(results[:,0]>0) and base[0]==len(common)
  primary=[(core[0]+'/refined',k+'/refined')for k in core[1:]]
  if core=='ABGT':primary+=[('B/refined','T/refined'),('B/refined','G/refined'),('G/refined','T/refined')]
  for x,y in primary+[(a+'/ctc',a+'/refined')for a in core]:
   for j,k in enumerate(['boundary_mae_ms','both_50ms_pct','both_100ms_pct']):
    u,v=[1+methods.index(meth)*p+j for meth in [x,y]]
    point=(base[v]-base[u])/base[0]
    result=(results[:,v]-results[:,u])/results[:,0]
    lo,hi=np.percentile(result,[2.5,97.5])
    yield dict(device=device,reference=x,arm=y,metric=k,common_words=len(common),unit='ms'if j==0 else'pp',
       delta=float(point),low=float(lo),high=float(hi),draws=n)
if __name__=='__main__':
 output=Path(sys.argv[1])
 writecsv(output/'timing-uncertainty.csv',paired_times(readcsv(output/'times.csv')))
