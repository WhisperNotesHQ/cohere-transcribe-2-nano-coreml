"""Score locally captured events. Outputs verified counts and digests, no speech or recognized strings."""
from pathlib import Path
import collections,hashlib,math,statistics as st,itertools,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paired import writecsv,readcsv,quantile
from normalizer import units,distance
from quality import score,word_boundaries,status,compare,summarize_text,summarize_timing,text_sha,list_sha,aligned
CORE='ABGT'
WIDE='ABGTRSCDIJ'
PAIRS=('AB','AG','AT','BG','BT','GT','BR','BS','RS','ST','RG','CI','DJ')
def check_table(items,batch,phase,expected=1):
 expected_order=[v['id']for v in batch]
 rows=[x for x in items if x['phase']==phase]
 assert [v['id']for v in rows]==expected_order,(phase,len(rows),len(expected_order),[x['id']for x in rows[:3]])
 for x,v in zip(rows,batch):
  assert x['lang']==v['lang'] and x['sha']==v['sha256'] and x['audio']==v['frames']/16000,(phase,x['id'])
  assert x['seconds']>=x['ttft']>0 and x['cpu']>=0
  if 'labels'in x:
   assert all(math.isfinite(p) and 0<=p<=1.000001 for p in x['prob'])
   sc=status(x)
   assert sc['inverted']+sc['out_of_range']==x['bounds'] or (sc['inverted'] and sc['out_of_range'])
 return rows
def transcription(data,output,refs,sources,pairs=PAIRS):
 records=[];diff=[]
 index={x['id']:x for x in sources}
 for dev,groups in data.items():
  for a,rows in groups.items():
   passed=set()
   for raw in rows:
    k=raw['id'];lang,text=refs[k];src=index[k]
    assert k not in passed and lang==raw['lang']==src['lang']and raw['sha']==src['pcm_sha256']
    passed.add(k)
    assert src['group'] in ('base','probes','extra')
    z=score(raw,text,src['group']);assert z['normalized_sha256']==src['text_sha256']
    records.append(dict(device=dev,arm=a,**z))
  for x,y in pairs:
   if x not in groups or y not in groups:continue
   assert len(groups[x])==len(groups[y])
   for a,b in zip(groups[x],groups[y]):
    diff.append(dict(device=dev,reference=x,arm=y,group=index[a['id']]['group'],**compare(a,b)))
 emit(output,'scores',records)
 emit(output,'errors',summarize_text(records))
 emit(output,'comparisons',diff)
 emit(output,'parity',parity(diff))
 if len(data)>1:cross(data,output,'text')
 return records
def cross(data,output,suite):
 rows=[]
 for a,b in itertools.combinations(sorted(data),2):
  for arm in sorted(set(data[a])&set(data[b])):
   assert len(data[a][arm])==len(data[b][arm])
   for u,v in zip(data[a][arm],data[b][arm]):
    rows.append(dict(device=a+'/'+b,group=suite,arm=arm,reference=arm,**compare(u,v)))
 if rows:
  emit(output,suite+'-hardware',rows)
  emit(output,suite+'-hardware-parity',parity(rows))
def parity(entries):
 g=collections.defaultdict(list)
 for x in entries:
  g[x['device'],x['group'],x['reference'],x['arm']].append(x)
 for (device,group,a,b),lst in sorted(g.items()):
  totals={k:sum(int(r[k])for r in lst) for k in ('same_text','same_ids','same_label_list','same_word_times','same_within_us','matched_list_words','changed_words','shifted_over_10ms','shifted_over_50ms','shifted_over_100ms','changed_ctc','ctc_over_100ms')}
  largest=lambda k:max([float(x[k])for x in lst if x[k]!=''],default='')
  yield dict(device=device,group=group,reference=a,arm=b,clips=len(lst),**totals,max_ms=largest('max_ms'),confidence_delta_max=largest('confidence_delta_max'))
def emit(folder,key,rows):
 writecsv(folder/(key+'.csv'),rows)
def timing(data,output,spans,core=CORE,pairs=PAIRS):
 points=[];changes=[];quality=[]
 for dev,groups in data.items():
  for a,rows in groups.items():
   assert set(x['id']for x in rows)==set(spans)
   for raw in rows:
    quality.append(dict(device=dev,arm=a,clip=raw['id'],**status(raw)))
    for item in word_boundaries(raw,spans[raw['id']]):
     points.append(dict(device=dev,arm=a,**item))
  for a,b in pairs:
   if a in groups and b in groups:
    for u,v in zip(groups[a],groups[b]):changes.append(dict(device=dev,group='timing',reference=a,arm=b,**compare(u,v)))
 emit(output,'times',points);emit(output,'time-integrity',quality)
 emit(output,'time-summary',summarize_timing(points,core))
 for dev,groups in data.items():
  if len(groups)>len(core):
   emit(output,'time-all-'+dev,summarize_timing([v for v in points if v['device']==dev],list(groups)))
 if changes:
  emit(output,'timing-changes',changes);emit(output,'timing-parity',parity(changes))
 if len(data)>1:cross(data,output,'time')
def shifts(data,output):
 rec=[];points=[]
 for dev,groups in data.items():
  for a,rows in groups.items():
   lookup={x['id']:x for x in rows}
   for v in rows:
    key,gap=v['id'].split('_');ms=int(gap)
    if ms==0:continue
    u=lookup[key+'_0000']
    pairs=aligned(u['labels'],v['labels'])
    same=u['labels']==v['labels']
    rec.append(dict(device=dev,arm=a,id=v['id'],pad_ms=ms,baseline_words=len(u['labels']),padded_words=len(v['labels']),identical_text=int(u['text']==v['text']),
      identical_labels=int(same),paired_words=len(pairs),**status(v)))
    for j,k in pairs:
     for method,key in [('ctc','ctc'),('refined','words')]:
      e,f=u[key][j];x,y=v[key][k]
      points.append(dict(device=dev,arm=a,id=v['id'],kind=method,word=j,pad_ms=ms,identical_labels=int(same),start_error_ms=1000*(x-e)-ms,end_error_ms=1000*(y-f)-ms))
 emit(output,'padding',rec);emit(output,'padding-paired',points)
def stress(data,output,warm,refs):
 rec=[]
 for dev,groups in data.items():
  for a,rows in groups.items():
   for v in rows:
    name=v['id']
    lang=v['lang']
    style='silence' if name.startswith('silence') else 'pause' if name.startswith('pause') else 'quiet'
    truth=[]
    if style!='silence':
     lng,ref=refs[warm[int(name[-1])]['id']];assert lng==lang
     truth=units(ref,lang)*(2 if style=='pause' else 1)
    hyp=units(v['text'],lang)
    rec.append(dict(device=dev,arm=a,id=name,kind=style,lang=lang,duration_s=v['audio'],tokens=v['count'],reference_units=len(truth),output_units=len(hyp),
       edits=distance(truth,hyp),timed=len(v['words']),**status(v)))
 emit(output,'stress',rec)
def short(data,output,suite):
 rows=[]
 for dev,groups in data.items():
  for a,events in groups.items():
   byid=collections.defaultdict(list)
   for x in events:
    if x['phase']==suite+'0':continue
    byid[x['id']].append(x)
   for k,part in byid.items():
    assert len(part)==3 and [x['phase'] for x in part]==[suite+str(j)for j in range(1,4)]
    dur=part[0]['audio']
    bucket=('%06d'%round(dur*1000)) if suite=='probe' else ('00_02'if dur<=2 else '02_05'if dur<=5 else '05_06')
    med=lambda m:1000*st.median(x[m]for x in part)
    rows.append(dict(device=dev,arm=a,bucket=bucket,id=k,language=part[0]['lang'],duration=dur,shape=part[0]['bucket'],
        nonempty=int(all(x['text'].strip() for x in part)),same_text=int(len({x['text']for x in part})==1),
        same_times=int(len({list_sha(x['words'])for x in part})==1),issues=sum(int(bool(x['note']or x['bounds']or x['order']or x['truncated']))for x in part),
        ttft=med('ttft'),wall=med('seconds'),cpu=med('cpu')))
 tab=collections.defaultdict(list)
 for x in rows:tab[x['device'],x['arm'],x['bucket']].append(x)
 final=[]
 for (dev,arm,bucket),group in sorted(tab.items()):
  m=lambda k:st.median(x[k]for x in group)
  final.append(dict(device=dev,arm=arm,group=bucket,n=len(group),ttft_p50_ms=m('ttft'),wall_p50_ms=m('wall'),
    wall_p95_ms=quantile([v['wall']for v in group],.95),cpu_p50_ms=m('cpu'),nonempty=sum(x['nonempty']for x in group),
    stable_text=sum(x['same_text']for x in group),stable_times=sum(x['same_times']for x in group),issues=sum(x['issues']for x in group)))
 if suite!='short':emit(output,suite+'-by-clip',rows)
 emit(output,suite+'-summary',final)
def untimed(data,output,baselines):
 rows=[]
 for dev,groups in data.items():
  for a,events in groups.items():
   baseline=baselines[dev][a]
   assert [x['sha']for x in events]==[x['sha']for x in baseline]
   for v,w in zip(baseline,events):
    assert not w['words'] and not w['note']
    rows.append(dict(device=dev,arm=a,id=w['id'],ts_off_ms=w['seconds']*1000,ts_off_cpu_ms=1000*w['cpu'],ts_off_ttft_ms=w['ttft']*1000,
      same_text=int(v['text']==w['text']),same_ids=int(v['idsSha']==w['idsSha'])))
 emit(output,'text-only',rows)
