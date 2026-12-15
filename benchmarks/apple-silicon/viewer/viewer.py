"""Package already audited reductions and recompute every plotted point from process measurements."""
from pathlib import Path
import statistics as st
import csv,sys,json,math
here=Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import report
def build(kit:Path, skeleton:Path, dst:Path, partial=False):
 data={}
 for dev in ['M5','A14']:
  studies={}
  for phase in ('final','ablation'):
   cfg=kit/'plans'/(dev+'-'+phase+'.json')
   if not cfg.is_file() and partial:continue
   for study,task,order,cool in json.loads(cfg.read_bytes())['runs']:
    q=kit/'results'/dev/study
    if partial:
     q=here.parent/'private/paired6'/dev/study
     if not (q/'measured.json').is_file():continue
     q=q/'masked'
    arms,totals,effects,diffs=report.load(q)
    assert arms==order
    key=json.loads((q/'revealed/key.json').read_bytes())['map']
    proc=report.data(q/'process.csv')
    points={}
    keys=['run_ms','peak_MiB','start_ms','load_ms','cpu_ms','warmup_ms']
    if study=='Single':
     assert task=='bench' and all(int(q['n'])==8 and math.isclose(float(q['load_and_warm_ms']),float(q['load_ms'])+float(q['warmup_ms'])) for q in proc)
     keys.insert(1,'load_and_warm_ms')
    for a in arms:
     values=sorted([u for u in proc if key[u['code']]==a],key=lambda u:int(u['block']))
     assert [int(x['block'])for x in values]==list(range(8))
     points[a]={}
     for k in keys:
      v=[float(r[k])for r in values]
      if not min(v)>0:assert max(v)==0;continue
      assert math.isclose(st.median(v),float(totals[a][k]),abs_tol=1e-5)
      points[a][k]=[st.median(v),*v]
    pairs={}
    for (x,y),diff in diffs.items():
     rec={'text':int(diff['text']),'time':int(diff['times']),'total':int(diff['rows']),'unique':int(diff['distinct_any_diff']),'distinct':int(diff['distinct_inputs'])}
     for k in keys:
      if k not in points[x]:continue
      r=effects[x,y,k]
      a=points[x][k][1:]
      b=points[y][k][1:]
      ratios=[100*(1-z/v)for v,z in zip(a,b)]
      assert math.isclose(st.median(ratios),float(r['saved_pct']),abs_tol=1e-5)
      assert sum(z>0 for z in ratios)==int(r['win'])
      rec[k]=[float(r['saved_pct']),int(r['win']),float(r['ref_first_pct']),float(r['cand_first_pct'])]
     pairs[x+y]=rec
    assert len(pairs)==len(arms)*(len(arms)-1)
    studies[study]={'phase':phase,'arms':arms,'points':points,'pairs':pairs}
  if studies:data[dev]=studies
 assert data and (partial or set(data)=={'A14','M5'})
 def reduce(x):
  if isinstance(x,dict):return {k:reduce(v)for k,v in x.items()}
  if isinstance(x,list):return [reduce(v)for v in x]
  return round(x,6)if isinstance(x,float)else x
 payload=json.dumps(reduce(data),separators=(',',':'),ensure_ascii=False,allow_nan=False)
 assert '<'not in payload and 'http' not in payload
 template=skeleton.read_text()
 assert template.count('REPLACE_WITH_VERIFIED_DATA')==1
 result=template.replace('REPLACE_WITH_VERIFIED_DATA',payload)
 assert len(result.encode())<1024*1024
 with dst.open('x')as f:f.write(result)
 print(sum(map(len,data.values())),'studies',len(result.encode()),'bytes')
if __name__=='__main__':
 assert len(sys.argv)in (4,5)
 if len(sys.argv)==5:assert sys.argv[-1]=='--partial'
 build(*map(Path,sys.argv[1:4]),partial=len(sys.argv)==5)
