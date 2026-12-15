from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paired import readcsv,writecsv,quantile
def diag(folder):
 rows=readcsv(folder/'stress.csv')
 translations=readcsv(folder/'padding.csv')
 matches=readcsv(folder/'padding-paired.csv')
 summary=[]
 for dev,a in sorted(set((s['device'],s['arm'])for s in rows)):
  part=lambda xs:[v for v in xs if v['device']==dev and v['arm']==a]
  silence=[v for v in part(rows)if v['kind']=='silence']
  assert len(silence)==14
  per=dict(device=dev,arm=a,silences=len(silence),text_on_silence=sum(1-int(x['empty_text'])for x in silence),
   units_on_silence=sum(int(x['output_units'])for x in silence))
  for mode in ['quiet','pause']:
   xs=[v for v in part(rows)if v['kind']==mode]
   assert len(xs)==8
   for field in ['edits','reference_units','empty_text','warning','capped','out_of_range','overlap']:
    per[mode+'_'+field]=sum(int(x[field])for x in xs)
  tr=part(translations)
  assert len(tr)==16
  both=[v for v in part(matches)if v['kind']=='refined' and int(v['identical_labels'])]
  off=[max(abs(float(v[k]))for k in ('start_error_ms','end_error_ms'))for v in both]
  assert len(both)==sum(int(v['baseline_words'])for v in tr if int(v['identical_labels']))
  per.update(shifted=len(tr),same_text=sum(int(v['identical_text'])for v in tr),same_word_list=sum(int(v['identical_labels'])for v in tr),
    kept_intervals=len(both),residual_p50_ms=quantile(off,.5)if off else '',residual_p95_ms=quantile(off,.95)if off else '',
    residual_max_ms=max(off)if off else '',over_100=sum(x>100+1e-5 for x in off))
  summary.append(per)
 return summary
if __name__=='__main__':
 folder=Path(sys.argv[1]);rows=diag(folder)
 writecsv(folder/'edge-cases.csv',rows)
 for x in rows:
  print(*[x[k]for k in ['device','arm','text_on_silence','quiet_edits','pause_edits','same_text','same_word_list','kept_intervals','residual_p95_ms','over_100']])
