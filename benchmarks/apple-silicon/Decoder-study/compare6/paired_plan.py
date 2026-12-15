"""Create balanced schedules from a seed. Freeze per-device designs before revealing any held-out results."""
import csv,hashlib,json,math,os,random,time,statistics as st
from pathlib import Path
from itertools import permutations,combinations
assert __debug__
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
 return h.hexdigest()
def openjson(p):return json.loads(Path(p).read_bytes())
def lines(p):return list(map(json.loads,Path(p).read_bytes().splitlines()))
def write(p,obj):
 with Path(p).open('x') as f:json.dump(obj,f,indent=1,sort_keys=True);f.write('\n')
def append(p,obj):
 with Path(p).open('a')as f:f.write(json.dumps(obj,sort_keys=True)+'\n')
def export(p,records):
 v=list(records);assert v
 with Path(p).open('x',newline='')as out:
  w=csv.DictWriter(out,list(v[0]),lineterminator='\n')
  w.writeheader();w.writerows(v)
def table(p):
 with Path(p).open(newline='')as fp:return list(csv.DictReader(fp))
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def report(*values):print(time.strftime('%T'),*values,flush=True)
def arm_order(arms,r):
 n=len(arms);assert n in (2,4) and len(set(arms))==n
 # A 4x4 Williams square followed by a second, independently permuted square.
 # Every arm precedes each other arm in four of the eight blocks.
 templates=[[0,1,3,2],[1,2,0,3],[2,3,1,0],[3,0,2,1]] if n==4 else [[0,1],[1,0]]
 data=[]
 for i in range(8//n):
  pool=list(arms);r.shuffle(pool)
  z=[''.join(pool[j]for j in t)for t in templates];r.shuffle(z)
  data.extend(z)
 for a in arms:
  assert all(sum(row[j]==a for row in data)==8//n for j in range(n))
  assert all(sum(row.index(a)<row.index(b) for row in data)==4 for b in arms if b!=a)
 return data
def plan(seed,platform,name,template,raw,context,first=0):
 assert (platform in ('M5','A14','local')) and name.isalnum()
 assert template in ('bench','packLong','pack8','packShort','packSet#','live1s#','live2s#','corpus#','packDev','packEdge','packMixed','live1s','live2s','slim','stressPilot')
 assert raw.isascii() and raw.isalnum() and len(set(raw))==len(raw) and len(raw)in (2,4)
 if platform=='A14':
  assert 'B'not in raw or template in ('bench','pack8')
  assert 'G'not in raw and (not set(raw)&set('6789') or template.startswith('live'))
 key=digest([seed,platform,name,template,raw])
 # Reuse the archived random seeds for the eight relabeled prefix schedules.
 # Each lookup includes the seed, platform, public name, suite and arms.
 # See PUBLICATION.md at the benchmark root. Other designs use the normal hash.
 key={
  '144044e73fdf3a66a1a52942591f7f37e10e8a8b91a4dde16217ccc055c2de75': 'd056cdd1b8ff53344b771bf7cbd1db8991c903995fb170f35f6e6a4c891cc114',
  '2f640f331160b3e5666838589cf2b2fd7ce486de8595c1c313ba5de8727c21a0': 'a4cc604430236753d1e1e611ed2a39edcad060bcaaab04ed8ffe8389cd8feae6',
  '4bc9fe590b38df6b3abf8c86410cbacf4cdf89c6629c2960dc55a74f13e2b5e9': 'a9cb4052be12a1a78a2b5f071fcc083478f560962871f6fc2e00c3ebfc6b2546',
  '63a73ebca4781856a9d65e59c32c21a1b37d96c1a7e5aaff19066da06fa37856': 'e7690c1733bece8f2a79024bf78c2c4fb46dfb86a500dfef4b15b0094ddebdff',
  'd9459bc3b1d2838569be4976a911cd1e790abde7bd73d9fac76d73ea14b5fef2': '715a14fac07d86315ba6055c954611f9558f4c575e8204b249b5998977955949',
  'e9acab0312dca3e9cc05febe05dcc27105a07d9dabb75ef338c5eb996e6a3bba': 'c35c7bb4a4f6512b91764d555ade9a5ed7c4ab32aa3ff2a33501ccdaa9c57874',
  'efc6f6a9abe493af3e636d0964258831f1a3106ccf5636572373d7940cf8dc51': 'fd89fe69a2638ae72f8d13955be68be2c939338ec546488cedf2abbbdaf82fe4',
  'f2ccc56787291f8673f7bf190d457c8dfdf82565f008c2539d598f6b8d85a0f4': '0be8a879bbcdb1156912be4e6ea18040888c7484fa1083c312ea7d58e4620735',
 }.get(key,key)
 r=random.Random(int(key,16))
 mapping=dict(zip(r.sample(list('KLMNOPQRSTUVWX'),len(raw)),raw))
 order=arm_order(list(mapping),r)
 folds=list(range(8));r.shuffle(folds)
 blocks=[dict(task=template.replace('#',str(folds[i])),order=o)for i,o in enumerate(order)]
 masked=dict(platform=platform,name=name,suite=template,commitment=digest(mapping),blocks=blocks,first=first)
 entries=dict(seed=seed,template=template,raw=raw,key=key,map=mapping,context=context)
 return masked,entries
def emit(folder,spec,commit):
 root=Path(folder)
 if not root.exists():
  root.mkdir(parents=True)
  write(root/'key.json',commit)
  write(root/'design.json',spec)
  write(root/'run.json',dict(unix=time.time(),design=sha(root/'design.json'),key=sha(root/'key.json')))
 else:
  assert spec==openjson(root/'design.json')and commit==openjson(root/'key.json')
  meta=openjson(root/'run.json')
  assert meta['design']==sha(root/'design.json')and meta['key']==sha(root/'key.json')
def preflight(ledger,root,device,name):
 spec,defn=[openjson(root/k) for k in ('design.json','key.json')]
 assert spec['platform']==device and spec['name']==name
 assert (spec,defn)==plan(defn['seed'],device,name,defn['template'],defn['raw'],defn['context'])
 assert defn['context']==ledger
 emit(root,spec,defn)
 return spec,defn
def quantile(vals,q):
 a=sorted(vals);j=(len(a)-1)*q;k=int(j);return a[k]+(a[min(k+1,len(a)-1)]-a[k])*(j-k)
def contrast(x,y,order):
 assert len(x)==len(y)==len(order)==8 and sum(order)==4 and min(x+y)>0
 d=[100*(1-b/a)for a,b in zip(x,y)]
 assert all(math.isfinite(v)for v in d)
 wins=sum(v>0 for v in d);losses=sum(v<0 for v in d)
 n=wins+losses
 p=min(1.,2*sum(math.comb(n,j)for j in range(1+min(wins,losses)))/(2**n))
 first=st.median(t for t,u in zip(d,order)if u)
 last=st.median(t for t,u in zip(d,order)if not u)
 median=st.median(d)
 # Distribution-free interval [min,max] has 99.22% coverage for the population
 # median with eight independent continuous blocks. We report it as observed
 # range only because all blocks come from the same device.
 return dict(reference=st.median(x),candidate=st.median(y),absolute=st.median(a-b for a,b in zip(x,y)),saved_pct=median,win=wins,loss=losses,sign_p=p,
             min_pct=min(d),q25_pct=quantile(d,.25),q75_pct=quantile(d,.75),max_pct=max(d),
             ref_first_pct=first,cand_first_pct=last,passes=int(wins>=7 and min(first,last)>0 and median>=3))
if __name__=='__main__':
 for n in [2,4]:
  for seed in range(100):
   p,k=plan(seed,'local','test','bench','ABTp'[:n],{})
   assert len(p['blocks'])==8 and p['commitment']==digest(k['map'])
 print('200 balanced assignments and constraints verified')

