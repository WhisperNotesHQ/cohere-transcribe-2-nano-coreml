"""Score complete single-window recognition against held-out human references. Never write words."""
import sys,itertools,collections,statistics,math
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path[0:0]=[str(here.parent/'compare6'),str(here.parent/'kit'),str(here.parent.parent/'release/kit')]
from paired_plan import *
from quality import score as score_record, compare as compare_record
from paired_errors import paired_errors
from score import verify as recheck
import numpy as np
assert __debug__
def rates(scores):
 groups=collections.defaultdict(list)
 for r in scores:
  for stratum in [r['lang'],'pooled']:
   groups[r['device'],r['arm'],r['metric'],stratum].append(r)
 for (device,arm,metric,level),rs in sorted(groups.items()):
  total=lambda c:sum(int(r[c]) for r in rs)
  yield dict(device=device,arm=arm,metric=metric,lang=level,clips=len(rs),ref_units=total('ref_units'),edits=total('edits'),
        rate_pct=100.*total('edits')/total('ref_units'),**{k:total(k) for k in 'empty_text no_intervals warning capped nonfinite out_of_range outside_exact_audio inverted zero_length unordered overlap'.split()})
def collect(root,fn,refs):
 p=root/'masked'
 recheck(p)
 spec=openjson(p/'design.json')
 k=openjson(p/'revealed/key.json')
 assert spec['suite']=='corpus#' and len(spec['blocks'])==8
 raw=k['raw'];n=len(raw)
 assert len(set(raw))==n
 lookup={x['id']:x for x in openjson(fn)}
 assert len(lookup)==224 and len({x['sha256']for x in lookup.values()})==224
 assert collections.Counter(x['lang']for x in lookup.values())==collections.Counter({l:16 for l in set(x['lang']for x in lookup.values())})
 refs=openjson(refs)
 assert set(lookup)==set(refs)
 receipts={(r['code'],r['id']):r for r in table(p/'per-clip.csv')}
 assert len(receipts)==224*n
 samples=[];diff=[]
 for b,s in enumerate(spec['blocks']):
  records={}
  block=openjson(root/f'block{b:02}.json')
  assert ''.join(x['code']for x in block)==s['order']
  for job in block:
   code=job['code']
   f=root/job['receipt']
   assert job['valid'] and sha(f)==job['hash']
   chunks=lines(f)
   assert chunks[0]['suite']==s['task'] and chunks[-1]['phase']=='complete'
   active=[x for x in chunks if x['phase']in ('measured','qa','pilot')]
   assert len(active)==28
   for x in active:
    ident=x['id'];target=lookup[ident];ref=refs[ident]
    signed=receipts.pop((code,ident))
    assert int(signed['block'])==b and signed['pcm']==target['sha256']==x['sha'] and signed['lang']==target['lang']==x['lang']==ref[0]
    row=score_record(x,ref[1],'holdout224')
    assert row['normalized_sha256']==target['ref'] and signed['text']==row['text_sha256']
    assert row['ids_sha256']==signed['ids'] and row['labels_sha256']==signed['labels']
    assert digest(x['words'])==signed['times'] and digest(x['ctc'])==signed['ctc']
    arm=k['map'][code]
    samples.append(dict(device=spec['platform'],arm=arm,pcm=x['sha'],block=b,**row))
    records.setdefault(ident,{})[arm]=x
  assert len(records)==28
  for v in records.values():
   for a,t in itertools.combinations(raw,2):
    diff.append(dict(device=spec['platform'],reference=a,arm=t,**compare_record(v[a],v[t])))
 assert not receipts and len(samples)==224*n and len(diff)==224*n*(n-1)//2
 return samples,diff
def calc(scores,arms):
 return {'rates':list(rates(scores)),'paired-errors':list(paired_errors(scores,[''.join(x)for x in itertools.combinations(arms,2)]))}
def summarize(d):
 for x in table(d/'paired-errors.csv'):
  if x['reference']=='A':
   print(x['device'],x['reference'],x['arm'],x['metric'],x['baseline_edits'],x['candidate_edits'],x['reference_units'],
     *[round(float(x[t]),4) for t in ['delta_pp','lo_pp','hi_pp']])
def publish(d,root,manifest,refs):
 d.mkdir(parents=True)
 samples,diff=collect(root,manifest,refs)
 export(d/'scores.csv',samples)
 export(d/'differences.csv',diff)
 k=openjson(root/'masked/revealed/key.json')
 for f,r in calc(samples,k['raw']).items():export(d/(f+'.csv'),r)
 write(d/'sealed.json',dict(arms=k['raw'],numpy=np.__version__,files={t.name:sha(t) for t in sorted(d.glob('*.csv'))}))
def check(d,folder,manifest):
 recheck(folder)
 key=openjson(folder/'revealed/key.json')
 k=openjson(d/'sealed.json')
 assert k['arms']==key['raw'] and all(sha(d/f)==v for f,v in k['files'].items())
 rows=table(d/'scores.csv')
 inputs={x['id']:x for x in openjson(manifest)}
 counted={(key['map'][r['code']],r['id']):r for r in table(folder/'per-clip.csv')}
 assert len(rows)==len(counted)==len(inputs)*len(k['arms']) and len(inputs)==224
 index={}
 for r in rows:
  t=r['id'];u=r['arm']
  expected=counted.pop((u,t));req=inputs[t]
  assert r['pcm']==expected['pcm']==req['sha256'] and r['lang']==expected['lang']==req['lang']
  assert r['normalized_sha256']==req['ref'] and r['block']==expected['block']
  assert all(r[field]==expected[tag]for field,tag in [('ids_sha256','ids'),('text_sha256','text'),('labels_sha256','labels'),('tokens','tokens'),('timed_labels','words'),('intervals_sha256','times')])
  index[u,t]=r
 assert not counted
 seen=set()
 for t in table(d/'differences.csv'):
  pair=t['reference'],t['arm'],t['id']
  assert pair not in seen and k['arms'].index(pair[0])<k['arms'].index(pair[1])
  seen.add(pair)
  x,y=index[pair[0],pair[2]],index[pair[1],pair[2]]
  for n,v in [('same_ids','ids_sha256'),('same_text','text_sha256'),('same_label_list','labels_sha256')]:
   assert int(t[n])==int(x[v]==y[v])
  assert int(t['same_word_times'])==int(t['same_label_list']=='1' and x['intervals_sha256']==y['intervals_sha256'])
 assert len(seen)==224*len(k['arms'])*(len(k['arms'])-1)//2
 for f,computed in calc(rows,k['arms']).items():
  stored=table(d/(f+'.csv'))
  assert len(stored)==len(computed)
  for rec,cmp in zip(stored,computed):
   assert rec.keys()==cmp.keys()
   for name,value in cmp.items():
    if isinstance(value,float):assert math.isclose(float(rec[name]),value,abs_tol=1e-10,rel_tol=1e-10)
    else:assert rec[name]==str(value)
 summarize(d)
if __name__=='__main__':
 cmd,path,*argv=sys.argv[1:]
 assert cmd in ('publish','check')
 globals()[cmd](Path(path),*map(Path,argv))

