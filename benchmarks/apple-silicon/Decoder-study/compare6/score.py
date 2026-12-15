"""Mechanical pairwise decisions. 'score' reads only coded inputs. 'reveal' verifies the commitment."""
import sys,itertools,collections,statistics as st
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paired_plan import *
metrics='run_ms cpu_ms peak_MiB end_MiB load_ms warmup_ms load_and_warm_ms first_ms start_ms ttft_ms alignment_ms latency_p50_ms latency_p95_ms'.split()
checks='ids text labels times ctc tokens words empty missing flag'.split()
def calc(folder):
 spec=openjson(folder/'design.json')
 arms=sorted(spec['blocks'][0]['order'])
 baseline=table(folder/'process.csv')
 ep=table(folder/'per-clip.csv')
 data={};clips=collections.defaultdict(dict)
 for row in baseline:
  b=int(row['block']);a=row['code']
  assert spec['blocks'][b]['order'][int(row['position'])]==a and row['suite']==spec['blocks'][b]['task']
  assert row['study']==spec['name']and row['device']==spec['platform']
  assert (a,b) not in data
  data[a,b]=row
 assert len(data)==8*len(arms) and {k[0] for k in data}==set(arms)
 for x in ep:
  k=x['code'],int(x['block'])
  t=x['id'],int(x['frames'])
  assert k in data and t not in clips[k]
  assert all(data[k][m]==x[m] for m in ('device','study','suite','block','position'))
  clips[k][t]=x
 for k,row in data.items():
  assert len(clips[k])==int(row['n'])
  assert all(sum(int(t[col])for t in clips[k].values())==int(row[target]) for col,target in [('tokens','tokens'),('flag','flagged'),('empty','empty'),('missing','missing')])
 differences=[];effects=[];totals=[]
 for a in arms:
  block=[data[a,i]for i in range(8)]
  totals.append(dict(code=a,rows=sum(int(t['n'])for t in block),distinct_audio=len({v['pcm']for i in range(8)for v in clips[a,i].values()}),
    **{f:sum(int(t[f])for t in block)for f in ('flagged','missing','empty','retry')},
    **{f:st.median(float(t[f])for t in block)for f in metrics}))
 for a,c in itertools.permutations(arms,2):
  same=[];unique={};refs=set()
  for i in range(8):
   m=clips[a,i];n=clips[c,i]
   assert m.keys()==n.keys()
   for t in m:
    x,y=m[t],n[t]
    assert x['pcm']==y['pcm'] and x['lang']==y['lang']
    idref=(x['pcm'],t[1]);refs.add(idref)
    diff={z:int(x[z]!=y[z])for z in checks}
    if any(diff.values()):unique[idref]=True
    same.append(diff)
  mismatches={z:sum(r[z]for r in same)for z in checks}
  differences.append(dict(a=a,b=c,rows=len(same),distinct_inputs=len(refs),distinct_any_diff=len(unique),**mismatches))
  order=[p['order'].index(a)<p['order'].index(c)for p in spec['blocks']]
  for metric in metrics:
   v=lambda x:[float(data[x,i][metric])for i in range(8)]
   r,s=v(a),v(c)
   if min(r+s)<=0:continue
   take=contrast(r,s,order)
   # Accuracy comparisons to other checkpoints are descriptive. For a drop-in
   # replacement we additionally require identical results and no new flags.
   eligible=int(take['passes'] and not unique and not any(int(data[c,i][z])for i in range(8)for z in ('flagged','missing')))
   effects.append(dict(a=a,b=c,metric=metric,**take,strict=eligible))
 return {'totals':totals,'differences':differences,'effects':effects}
def score(folder):
 result=calc(folder)
 for name,rows in result.items():export(folder/(name+'.csv'),rows)
 files=['design.json','per-clip.csv','process.csv']+[s+'.csv'for s in result]
 write(folder/'scored.json',{n:sha(folder/n)for n in files})
def reveal(folder,secret):
 seal=openjson(folder/'scored.json')
 assert all(sha(folder/n)==v for n,v in seal.items())
 k=openjson(secret);s=openjson(folder/'design.json')
 assert s['commitment']==digest(k['map'])
 assert (s,k)==plan(k['seed'],s['platform'],s['name'],k['template'],k['raw'],k['context'])
 check=calc(folder)
 def swap(v):
  return {f:k['map'][value]if f in ('a','b','code') else value for f,value in v.items()}
 dest=folder/'revealed'
 dest.mkdir()
 write(dest/'key.json',dict(map=k['map'],seed=k['seed'],raw=k['raw'],decision=sha(folder/'scored.json')))
 for name,rows in check.items():
  got=table(folder/(name+'.csv'))
  assert [{f:str(x)for f,x in v.items()}for v in rows]==got
  export(dest/(name+'.csv'),map(swap,rows))
 for x in map(swap,check['totals']):
  print(s['platform'],s['name'],x['code'],*[round(x[m],2)for m in ('run_ms','start_ms','cpu_ms','peak_MiB')],x['flagged'],x['missing'],x['empty'],x['retry'])
 for t in map(swap,check['effects']):
  if t['a']==k['raw'][0] and t['metric']=='run_ms':print(t['a'],t['b'],'paired %',round(t['saved_pct'],2),'wins',t['win'],'direction',t['passes'],'strict',t['strict'])
def verify(folder):
 seal=openjson(folder/'scored.json');s=openjson(folder/'design.json')
 assert all(sha(folder/n)==v for n,v in seal.items())
 k=openjson(folder/'revealed/key.json')
 assert k['decision']==sha(folder/'scored.json') and digest(k['map'])==s['commitment']
 assert s==plan(k['seed'],s['platform'],s['name'],s['suite'],k['raw'],{})[0]
 for key,v in calc(folder).items():
  rows=[{f:str(x)for f,x in t.items()}for t in v]
  assert table(folder/(key+'.csv'))==rows
  assert table(folder/'revealed'/(key+'.csv'))==[{f:k['map'][x] if f in ('a','b','code')else x for f,x in t.items()}for t in rows]
 print(s['platform'],s['name'],'recomputed and verified')
if __name__=='__main__':
 mode=sys.argv[1]
 assert mode in ['score','reveal','verify']
 globals()[mode](*map(Path,sys.argv[2:]))

