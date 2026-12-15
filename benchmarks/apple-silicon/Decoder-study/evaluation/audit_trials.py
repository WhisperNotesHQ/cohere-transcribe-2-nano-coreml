"""Keep process exclusions visible and verify all matched-block order and temperature constraints."""
import sys,math,collections,os
from pathlib import Path
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'compare6'))
from paired_plan import *
from run_mac import cond,metrics,permit
from score import verify
assert __debug__
def attempts(root):
 spec=openjson(root/'design.json');dev=spec['platform']
 proof=openjson(root/'measured.json')
 assert all(sha(root/f)==h for f,h in proof.items())
 work=lines(root/'attempts.jsonl')
 completed={r['receipt']:r for i in range(8)for r in openjson(root/f'block{i:02}.json')}
 env={}
 seen=set()
 key=openjson(root/'key.json')
 data=[]
 active=collections.defaultdict(list)
 for z in work:
  b=z['block'];pos=z['position'];att=z['attempt'];q=spec['blocks'][b]
  assert q['task']==z['task']and q['order'][pos]==z['code']
  assert (b,att,pos)not in seen
  seen.add((b,att,pos))
  scored=z.get('receipt')in completed
  if scored:
   assert completed.pop(z['receipt'])==z and z['valid'] and z['exit']==0 and z['reason']=='complete'
  f=root/z['receipt']if 'receipt'in z else None
  if f and z.get('hash'):assert sha(f)==z['hash']
  code=z['code']
  item=dict(block=b,attempt=att,position=pos,code=code,arm=key['map'][code],task=z['task'],outcome=z['reason'],
            measured=int(scored),exit=z.get('exit',''),wall_s=z.get('wall_s',''),sha256=z.get('hash',''))
  if f and f.is_file() and z.get('hash'):
   vals=lines(f)
   if scored:
    assert vals[0]['mode']==z['task']+item['arm'] and vals[-1]['phase']=='complete'
    assert all(v['status']['thermal']==key['context']['heat']and not v['status']['low']for v in vals)
   item['final_thermal']=vals[-1].get('status',{}).get('thermal','')
  else:item['final_thermal']=''
  if dev=='M5':
   for col in ['idle_pct','load1','compressed_MiB','min_idle_pct','during_idle_pct','during_load1','during_compressed_MiB','during_samples','during_conditions_met']:
    item[col]=''
   if 'span' in z:
    name=z['env']
    if name not in env:env[name]={v['seq']:v for v in lines(root/name)}
    start,last,end=z['span'];e=env[name]
    pre=[e[j]for j in range(start,last+1)]
    during=[e[j]for j in range(last+1,end+1)]
    assert metrics(pre)==z['before']
    assert permit(pre,active[b,att],key['context']['heat'])
    active[b,att].append(metrics(pre))
    ok=bool(during) and all(cond(v,key['context']['heat'])for v in during)
    if scored:assert ok
    assert not during or metrics(during)==z['during']
    item.update(dict(zip(['idle_pct','load1','compressed_MiB'],metrics(pre))))
    item.update(min_idle_pct=min(w['idle_pct'] for w in pre),during_samples=len(during),during_conditions_met=int(ok))
    if during:item.update(dict(zip(['during_idle_pct','during_load1','during_compressed_MiB'],metrics(during))))
  data.append(item)
 assert not completed
 return data
def publish(root,out):
 verify(root/'masked')
 out.mkdir(parents=True)
 for q in sorted((root/'masked').rglob('*')):
  if not q.is_file():continue
  assert q.suffix in ('.json','.csv')
  nm=str(q.relative_to(root/'masked'))
  assert nm in ('design.json','per-clip.csv','process.csv','scored.json','totals.csv','differences.csv','effects.csv','revealed/key.json','revealed/totals.csv','revealed/effects.csv','revealed/differences.csv'),nm
  dest=out/nm;dest.parent.mkdir(exist_ok=True)
  content=q.read_bytes()
  # Keep exported tables portable. Check path roots and the current local account.
  deny=[b'/'+x for x in (b'Users/',b'private/',b'home/')]
  user=Path.home().name.encode()
  if len(user)>5:deny.append(user)
  assert all(s not in content for s in deny+[b'.app/',b'Cookie:'])
  with dest.open('xb')as f:f.write(content)
 export(out/'attempts.csv',attempts(root))
 k=openjson(root/'key.json')
 ctx=dict(k['context'])
 if 'local' in ctx:
  # Replays have a local build receipt, not the authors' preregistration.
  assert set(ctx)=={'binary','inputs','heat','local','plan','sampler','scripts'}
  ctx.update(kind='replay',spec=ctx['plan'],cool_s=0,sources=None,seed_doc=None,validation=None)
 write(out/'study.json',dict(activation=ctx.get('activation'),local=ctx.get('local'),temperature=ctx['heat'],kind=ctx['kind'],program=ctx['binary'],source=ctx['sources'],
  fixture_list=ctx['inputs'],plan=ctx['spec'],protocol=ctx['seed_doc'],order_commitment=sha(root/'run.json'),
  outcome=sha(root/'measured.json'),attempts=sha(out/'attempts.csv'),cool_s=ctx['cool_s'],inputs=ctx['validation'],code=ctx['scripts']))
def check(out):
 verify(out)
 spec=openjson(out/'design.json');params=openjson(out/'study.json')
 key=openjson(out/'revealed/key.json')
 assert params['kind']in ('final','ablation','diagnostic','replay')
 assert (params['kind']=='replay')==(params['local'] is not None)
 assert (params['kind'] in ('final','ablation'))==(params['activation'] is not None)
 assert params['attempts']==sha(out/'attempts.csv')
 scored={}
 attempts=table(out/'attempts.csv')
 used=set()
 for r in attempts:
  i=int(r['block']);p=int(r['position']);a=int(r['attempt'])
  assert (i,a,p)not in used
  used.add((i,a,p))
  assert r['task']==spec['blocks'][i]['task']and spec['blocks'][i]['order'][p]==r['code']and key['map'][r['code']]==r['arm']
  if int(r['measured']):
   assert r['outcome']=='complete' and int(r['exit'])==0 and r['final_thermal']==str(params['temperature'])
   assert len(r['sha256'])==64 and (i,p)not in scored
   if spec['platform']=='M5':
    assert float(r['idle_pct'])>=42 and float(r['min_idle_pct'])>=25 and float(r['load1'])<=10
    assert int(r['during_samples'])>=1 and int(r['during_conditions_met'])==1
   scored[i,p]=r
 n=len(key['raw'])
 assert len(scored)==8*n
 for j in range(8):
  rows=[scored[j,p] for p in range(n)]
  assert len(set(r['attempt']for r in rows))==1
  if spec['platform']=='M5':
   for col,tol in [('idle_pct',8),('load1',3),('compressed_MiB',512)]:
    v=[float(r[col])for r in rows]
    assert max(v)-min(v)<=tol+1e-8
 print(spec['platform'],spec['name'],len(scored),'scored',len(attempts)-len(scored),'excluded entries')
if __name__=='__main__':
 mode=sys.argv[1];assert mode in ['check','publish']
 globals()[mode](*map(Path,sys.argv[2:]))

