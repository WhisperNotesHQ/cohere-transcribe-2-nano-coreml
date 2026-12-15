"""Blockwise 2×2 decompositions at fixed weights. A positive interaction means the combined saving exceeded the sum."""
from pathlib import Path
import sys,statistics as st,math,collections
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'compare6'))
from paired_plan import *
from score import verify
# Matrix coordinates in order 00, 10, 01, 11. Only use truly crossed designs.
cases={
 'Host':('aehk','encoder_handles','host_path'),
 'Lookups':('kwvf','host_embedding','host_phase'),
 'Start':('pyrb','load_short_first','resident_and_padding'),
 'Overlap':('3452','ahead_encoder','defer_alignment')
}
def fourway(table_by_key,axes,arms,metric):
 # Save time or bytes in raw units. Do not splice stages from separate populations.
 for i in range(8):
  a,b,c,d=[float(table_by_key[i,k][metric]) for k in arms]
  if min(a,b,c,d)<=0:continue
  assert all(math.isfinite(f)for f in [a,b,c,d])
  yield dict(block=i,first_alone=a-b,second_alone=a-c,
       first_given_second=c-d,second_given_first=b-d,combined=a-d,interaction=b+c-a-d,
       interaction_ref_pct=100.*(b+c-a-d)/a)
def compute(folder):
 info=openjson(folder/'design.json')
 study=info['name']
 assert study in cases
 arms,x,y=cases[study]
 k=openjson(folder/'revealed/key.json')
 assert set(k['raw'])==set(arms)
 measurements=table(folder/'process.csv')
 lookup={(int(v['block']),k['map'][v['code']]):v for v in measurements}
 assert len(lookup)==len(measurements)==32
 for metric in ['run_ms','cpu_ms','peak_MiB','load_ms','load_and_warm_ms']+(['start_ms'] if study=='Start'else []):
  data=list(fourway(lookup,(x,y),arms,metric))
  assert len(data)==8
  mid=lambda key:st.median(row[key]for row in data)
  spread=[r['interaction']for r in data]
  yield dict(platform=info['platform'],study=study,metric=metric,first=x,second=y,order=arms,blocks=len(data),
         **{key:mid(key)for key in data[0]if key!='block'},
         min_interaction=min(spread),max_interaction=max(spread),positive_interactions=sum(v>0 for v in spread))
def main(folder,mode):
 out=folder/'factorial.csv'
 data=[]
 for name in sorted(cases):
  d=folder/name
  if not d.is_dir():continue
  verify(d);data.extend(compute(d))
 assert data
 if mode=='export':export(out,data)
 else:
  assert mode=='check'
  stored=table(out);assert len(stored)==len(data)
  for a,b in zip(stored,data):
   for k,v in b.items():
    if isinstance(v,float):assert math.isclose(float(a[k]),v,abs_tol=1e-9)
    else:assert a[k]==str(v)
 print(len(data),'fixed-weight factorial results verified')
if __name__=='__main__':main(Path(sys.argv[2]),sys.argv[1])
