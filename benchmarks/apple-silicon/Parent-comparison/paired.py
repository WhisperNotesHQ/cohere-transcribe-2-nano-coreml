"""Paired inference and stage timings. No inference across devices or datasets."""
import csv,hashlib,json,math,statistics as st,itertools
from pathlib import Path
from collections import defaultdict
STUDIES={"ABGT":("AB","AT","AG","BT","BG","GT"),"ABRS":("AB","AR","AS","BR","BS","RS"),"SELF":("SE","SL","EF","LF","SF"),"FPYT":("FP","FY","PT","YT","FT")}
PRIMARY={"ABGT":{"AT","BT"},"ABRS":{"BR","BS"},"SELF":{"SE","SL","LF","EF"},"FPYT":{"FP","FY","PT","YT"}}
METRICS='load_ms first_ms startup_ms first_pass_ms startup_8_ms warm_8_ms first_token_median_ms first_token_short_ms first_token_long_ms align_ms cpu_ms peak_MiB footprint_MiB encoder_ms prefill_ms decode_ms mel_ms'.split()
def quantile(values,p):
 s=sorted(values)
 assert s and 0<=p<=1
 q=(len(s)-1)*p;x=int(q)
 return s[x]+(s[min(x+1,len(s)-1)]-s[x])*(q-x)
def sign_p(values):
 n=sum(x!=0 for x in values);k=min(sum(x>0 for x in values),sum(x<0 for x in values))
 return min(1.,2*sum(math.comb(n,i)for i in range(k+1))/(2**n))
def describe(x,y,before):
 assert len(x)==len(y)==len(before)==8 and sum(before)==4
 assert all(a>0 and math.isfinite(a) for a in x+y)
 d=[100*(1-b/a) for a,b in zip(x,y)]
 u=st.median(v for v,f in zip(d,before)if f)
 v=st.median(v for v,f in zip(d,before)if not f)
 wins=sum(z>0 for z in d)
 med=st.median(d)
 return dict(n=8,baseline=st.median(x),candidate=st.median(y),absolute_saving=st.median(a-b for a,b in zip(x,y)),
    relative_saving_pct=med,min_pct=min(d),max_pct=max(d),wins=wins,baseline_first_pct=u,candidate_first_pct=v,
    p_sign=sign_p(d),direction=int(wins>=7 and min(u,v)>0 and med>=3),q25_pct=quantile(d,.25),q75_pct=quantile(d,.75))
def readcsv(f):
 with f.open(newline='')as fd:return list(csv.DictReader(fd))
def writecsv(p,rows):
 rows=list(rows);assert rows
 with p.open('w',newline='')as f:
  w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
  w.writeheader()
  for row in rows:
   assert row.keys()==rows[0].keys()
   w.writerow({k:(round(x,9) if type(x)==float else x)for k,x in row.items()})
def calc(directory):
 rows=readcsv(directory/'process.csv')
 groups=defaultdict(dict)
 for r in rows:
  d=groups[r['device'],r['study']]
  k=(int(r['block']),r['arm']);assert k not in d
  d[k]=r
 effects=[];interactions=[]
 for (device,study),table in groups.items():
  assert len(table)==32
  for i,k in enumerate('0132 1203 2310 3021 3021 2310 1203 0132'.split()):
   assert [table[i,study[int(a)]]['position']for a in k]==list("0123")
  for contrast in STUDIES[study]:
   a,b=contrast
   order=[int(table[i,a]['position'])<int(table[i,b]['position'])for i in range(8)]
   for metric in METRICS:
    def vals(x):return [float(table[i,x][metric]or 0)for i in range(8)]
    ref,mod=vals(a),vals(b)
    if min(ref+mod)<=0:continue
    about=describe(ref,mod,order)
    effects.append(dict(device=device,study=study,reference=a,arm=b,metric=metric,primary=int(contrast in PRIMARY[study] and metric=='warm_8_ms'),**about))
  if study in ('SELF','FPYT'):
   for key in ['warm_8_ms','startup_ms','peak_MiB','cpu_ms','first_pass_ms']:
    x=[]
    for i in range(8):
     y0,y1,y2,y12=[float(table[i,k][key])for k in study]
     x.append(y12-y2-y1+y0)
    interactions.append(dict(device=device,study=study,metric=key,median_interaction=st.median(x),min=min(x),max=max(x),below_zero=sum(t<0 for t in x)))
 return effects,interactions
def report(directory):
 effects,cross=calc(directory)
 writecsv(directory/'contrasts.csv',effects)
 if cross:writecsv(directory/'interactions.csv',cross)
 return effects
if __name__=='__main__':
 import sys
 out=report(Path(sys.argv[1]))
 for v in out:
  if v['primary']:
   print(v['device'],v['study'],v['reference']+'→'+v['arm'],'%.2f%%'%v['relative_saving_pct'],v['wins'],'of 8')
