"""Small deterministic proof that the score and commitment checks reject tampering."""
from pathlib import Path
import sys,os,tempfile,io,contextlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paired_plan import *
from score import score,verify,reveal,calc
from mask import normalize
def fake(task,secs,n,id='synthetic'):
 status=dict(thermal=1,low=False,footprint=200,peak=305)
 data=[dict(phase='begin',suite=task),dict(phase='load',seconds=1.)]
 manifest=[dict(id=id+str(i),frames=16000,lang='fr',sha256=digest(i))for i in range(n)]
 def x(v):
  return dict(phase='measured',id=v['id'],audio=1,lang='fr',sha=v['sha256'],text='test',ttft=.01,cpu=.12,seconds=secs,
   stages=dict(align=.01),count=1,words=[[.1,.3]],ctc=[[.1,.31]],labels=['test'],labelsSha=digest(['test']),idsSha=digest([3]))
 data.extend(dict(x(manifest[0]),phase='warm')for i in range(8))
 data.extend(x(v)for v in manifest);data.append(dict(phase='complete'))
 return normalize([dict(v,status=status) for v in data],manifest,task,1)
def fails(fn):
 try:fn()
 except AssertionError:return
 raise RuntimeError('expected rejection')
def smoke(n):
 with tempfile.TemporaryDirectory() as tmp:
  base=Path(tmp);dest=base/'mask';dest.mkdir()
  arms='ABTj'[:n];spe,key=plan(376,'local','Synthetic','bench',arms,{})
  write(base/'key.json',key)
  write(dest/'design.json',spe)
  p=[];c=[]
  for i,row in enumerate(spe['blocks']):
   for j,code in enumerate(row['order']):
    meta=dict(device='local',study='Synthetic',suite='bench',block=i,position=j,code=code)
    a,b=fake('bench',1-.1*arms.index(key['map'][code]),8)
    p.append(dict(**meta,**a));c.extend(dict(**meta,**z)for z in b)
  export(dest/'process.csv',p)
  export(dest/'per-clip.csv',c)
  score(dest)
  with contextlib.redirect_stdout(io.StringIO()):reveal(dest,base/'key.json')
  verify(dest)
  rows=table(dest/'revealed/effects.csv')
  x,=[r for r in rows if r['metric']=='run_ms'and r['a']=='A'and r['b']=='B']
  assert x['win']=='8'and round(float(x['saved_pct']),8)==10 and x['strict']=='1'
  with (dest/'process.csv').open('a')as f:f.write('\n')
  fails(lambda:verify(dest))
  rows=list(c)
  rows[0]=dict(c[0],times='changed')
  (dest/'per-clip.csv').unlink()
  export(dest/'per-clip.csv',rows)
  r=calc(dest)
  assert sum(x['times']for x in r['differences'])==2*(n-1)
  assert all(not x['strict']for x in r['effects']if c[0]['code']in [x['a'],x['b']])
if __name__=='__main__':
 smoke(2);smoke(4)
 fails(lambda:plan(1,'A14','Design','packLong','ABT2',{}))
 fails(lambda:plan(1,'A14','Design','bench','ABGT',{}))
 print('Both balanced schedules pass. Changed timings, invalid phone arms and edited files were detected.')

