"""Public scoring primitives for token and word alignment evaluation. Standard library only."""
import sys,math,json,hashlib,pathlib,statistics as stats,collections,csv
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from normalizer import units,distance
from paired import quantile,writecsv,readcsv
def text_sha(s):return hashlib.sha256(s.encode('utf-8')).hexdigest()
def list_sha(s):return text_sha(json.dumps(s,separators=(',',':'),ensure_ascii=False))
def aligned(ref,hyp):
 """Levenshtein with diagonal-first stable backtrace. Returns exact monotone word pairs."""
 a,b=len(ref),len(hyp)
 row=list(range(b+1));back=[bytearray(b+1)]
 for i,u in enumerate(ref,1):
  out=[i];decisions=bytearray(b+1)
  for j,w in enumerate(hyp,1):
   sub=row[j-1]+int(u!=w);delete=row[j]+1;insert=out[-1]+1
   v=min(sub,delete,insert);out.append(v)
   decisions[j]=0 if sub==v else (1 if delete==v else 2)
  row=out;back.append(decisions)
 hits=[]
 while a and b:
  op=back[a][b]
  if op==0:
   a-=1;b-=1
   if hyp[b]==ref[a]:hits.append((a,b))
  elif op==1:a-=1
  else:b-=1
 return list(reversed(hits))
def status(r):
 duration=r['audio']
 w=r['words']
 assert len(w)==len(r['ctc'])==len(r['labels'])
 assert len(r['prob'])==0 or len(r['prob'])==r['count']
 assert r['status']['thermal']in (0,1)
 valid=lambda a,b:math.isfinite(a) and math.isfinite(b)
 no_numbers=sum(not valid(a,b)for a,b in w)
 out=sum(a<0 or b>duration+.011 for a,b in w)
 inverse=sum(a>b for a,b in w)
 zero=sum(a==b for a,b in w)
 order=sum(a[0]>b[0]for a,b in zip(w,w[1:]))
 cross=sum(a[1]>b[0]+1e-8 for a,b in zip(w,w[1:]))
 assert r['order']==order
 return dict(empty_text=int(not r['text'].strip()),no_intervals=int(not w),warning=int(bool(r['note'])),capped=int(r['truncated']),nonfinite=no_numbers,
             out_of_range=out,outside_exact_audio=sum(a<0 or b>duration+1e-9 for a,b in w),inverted=inverse,zero_length=zero,unordered=order,overlap=cross)
def score(rec,ref,group):
 l=rec['lang'];zr=units(ref,l);zh=units(rec['text'],l)
 metric='CER' if l in ['ja','zh','ko']else'WER'
 assert zr
 s=''if metric=='CER'else' '
 info=dict(lang=l,group=group,id=rec['id'],metric=metric,ref_units=len(zr),hyp_units=len(zh),edits=distance(zr,zh),
           normalized_sha256=text_sha(s.join(zr)),text_sha256=text_sha(rec['text']),hyp_sha256=text_sha(s.join(zh)),
           tokens=rec['count'],ids_sha256=rec['idsSha'],prob_sha256=rec['probSha'],timed_labels=len(rec['words']),
           labels_sha256=rec['labelsSha'],intervals_sha256=list_sha(rec['words']),**status(rec))
 return info
def word_boundaries(rec,ref):
 """MF word-tier evaluation. Keep one timing per vendor word, without reassigning spans."""
 labels=[]
 for i,t in enumerate(rec['labels']):
  nt=units(t,'pt')
  if nt:labels.append((i,' '.join(nt)))
 refseq=[r[0]for r in ref]
 pairs=dict(aligned(refseq,[k for i,k in labels]))
 for n,(word,a,b)in enumerate(ref):
  j=labels[pairs[n]][0]if n in pairs else None
  for style,key in [('refined','words'),('ctc','ctc')]:
   vals=rec[key][j] if j is not None else None
   ok=vals is not None and 0<=vals[0]<vals[1]<=rec['audio']+.011
   start,end,iou='','',''
   if ok:
    c,e=vals
    start=round((c-a)*1000,6);end=round((e-b)*1000,6)
    iou=max(0,min(b,e)-max(a,c))/(max(b,e)-min(a,c))
   yield dict(clip=rec['id'],speaker=rec['id'][0],ref_index=n,kind=style,exact=int(j!=None),valid=int(ok),start_delta_ms=start,end_delta_ms=end,iou=iou)
def compare(rec,variant):
 assert rec['sha']==variant['sha']and rec['id']==variant['id']
 same=rec['labels']==variant['labels']
 assert len(rec['words'])==len(rec['ctc'])==len(rec['labels']) and len(variant['words'])==len(variant['ctc'])==len(variant['labels'])
 diffs=[]
 if same:
  for v,w in zip(rec['words'],variant['words']):
   diffs.append(round(1000*max(abs(a-b)for a,b in zip(v,w)),6))
 ctc_delta=[round(1000*max(abs(a-b)for a,b in zip(v,w)),6)for v,w in zip(rec['ctc'],variant['ctc'])] if same else []
 sameids=rec['idsSha']==variant['idsSha']
 confidence=bool(sameids and len(rec['prob']) and len(rec['prob'])==len(variant['prob']))
 md=max(abs(a-b)for a,b in zip(rec['prob'],variant['prob']))if confidence else ''
 return dict(id=rec['id'],lang=rec['lang'],same_text=int(rec['text']==variant['text']),same_ids=int(sameids),same_label_list=int(same),
             same_word_times=int(same and rec['words']==variant['words']),same_within_us=int(same and max(diffs,default=0)<=.001),matched_list_words=len(diffs),
             changed_words=sum(v>.001 for v in diffs),shifted_over_10ms=sum(v>10 for v in diffs),shifted_over_50ms=sum(v>50 for v in diffs),
             changed_ctc=sum(v>.001 for v in ctc_delta),ctc_over_100ms=sum(v>100 for v in ctc_delta),
             shifted_over_100ms=sum(v>100 for v in diffs),max_ms=max(diffs)if diffs else '',confidence_delta_max=md)
def describe_timing(points):
 points=list(points);ok=[p for p in points if int(p['valid'])]
 base=len(points)
 if not ok:raise ValueError('no matched valid intervals')
 a=[abs(float(x['start_delta_ms']))for x in ok];b=[abs(float(x['end_delta_ms']))for x in ok]
 u=[max(x,y)for x,y in zip(a,b)]
 count=lambda t:sum(x<=t for x in u)
 return dict(reference_words=base,recognized=sum(int(x['exact'])for x in points),valid_words=len(ok),coverage_pct=100*len(ok)/base,
     start_p50_ms=quantile(a,.5),start_p95_ms=quantile(a,.95),end_p50_ms=quantile(b,.5),end_p95_ms=quantile(b,.95),
     boundary_mae_ms=stats.mean(a+b),mean_iou=stats.mean(float(x['iou'])for x in ok),
     both_50ms=count(50),both_100ms=count(100),both_50ms_pct=100*count(50)/len(ok),both_100ms_pct=100*count(100)/len(ok),
     overall_50ms_pct=100*count(50)/base,overall_100ms_pct=100*count(100)/base)
def summarize_timing(points,armset):
 groups=collections.defaultdict(list)
 for row in points:
  if row['arm'] in armset:groups[row['device'],row['arm'],row['kind']].append(row)
 devices=sorted(set(x[0]for x in groups))
 for device in devices:
  byarm={(a,k):groups[device,a,k]for a in armset for k in ['refined','ctc']}
  index=lambda p:(p['clip'],int(p['ref_index']))
  assert len({frozenset(index(x)for x in table)for table in byarm.values()})==1
  common=set.intersection(*[{index(x)for x in table if int(x['valid'])}for table in byarm.values()])
  for (arm,kind),rows in byarm.items():
   for speaker in ['all','F','M']:
    for cohort in ['per_system','common']:
     scored=[x for x in rows if (speaker=='all'or x['speaker']==speaker) and (cohort=='per_system'or index(x)in common)]
     yield dict(device=device,arm=arm,kind=kind,speaker=speaker,cohort=cohort,**describe_timing(scored))
def summarize_text(rows):
 groups=collections.defaultdict(list)
 for row in rows:
  for lang in ('all',row['lang']):
   groups[row['device'],row['arm'],row['group'],lang,row['metric']].append(row)
 for (device,arm,group,lang,metric),part in sorted(groups.items()):
  total=sum(int(x['ref_units'])for x in part);edits=sum(int(x['edits'])for x in part)
  counts={k:sum(int(x[k]) for x in part) for k in 'empty_text no_intervals warning capped nonfinite out_of_range outside_exact_audio inverted zero_length unordered overlap'.split()}
  yield dict(device=device,arm=arm,group=group,lang=lang,metric=metric,clips=len(part),reference=total,edits=edits,rate_pct=100*edits/total,**counts)
if __name__=='__main__':
 assert aligned([],[])==[]and aligned(['a'],['b'])==[]and aligned(['a','b','b'],['a','x','b','b'])==[(0,0),(1,2),(2,3)]
 assert distance(['a','b'],['b'])==1
 w={'labels':['Olá,','três','quatro.'],'words':[[.05,.18],[.3,.34],[.42,.58]],'id':'F-000','audio':.8,'ctc':[[0,.2],[.3,.4],[.4,.6]]}
 t=list(word_boundaries(w,[('olá',.0,.2),('dois',.2,.3),('três',.3,.4),('quatro',.4,.6)]))
 vals=describe_timing([v for v in t if v['kind']=='refined'])
 assert vals['valid_words']==3 and vals['both_50ms']==2 and vals['both_100ms']==3 and vals['coverage_pct']==75
 assert quantile([1,2,3,4],.5)==2.5
 print('alignment, sample denominators and normalization checks passed')
