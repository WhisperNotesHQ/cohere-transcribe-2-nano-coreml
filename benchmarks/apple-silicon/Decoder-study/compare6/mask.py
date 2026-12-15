"""Normalize receipts without publishing any audio, personal path, or transcript. Preserve the interval endpoints."""
import sys,math,statistics as st,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paired_plan import *
def expect(root,task):
 inputs=root/'compare/twin/search/inputs'
 if task=='bench'or task=='pack8':return openjson(root/'data/items.json')
 if task.startswith(('packSet','corpus')):name='confirm'+task[-1]
 elif task.startswith('live'):
  name='confirm'+task[-1] if task[-1].isdigit()else 'live'
 else:name=dict(packShort='short',packLong='long',packDev='stressPilot',packEdge='edge',packMixed='mixed',slim='pilot',stressPilot='stressPilot')[task]
 return openjson(inputs/(name+'.json'))
def normalize(rows,manifest,task,heat):
 assert rows[0]['suite']==task and rows[0]['phase']=='begin' and rows[1]['phase']=='load' and rows[-1]['phase']=='complete'
 assert all(x['status']['thermal']==heat and not x['status']['low']for x in rows)
 assert all(x['status']['peak']>0 for x in rows)
 pack=task.startswith('pack');live=task.startswith('live')
 warm=[x for x in rows if x['phase'] in ('warm','first8')]
 elapsed=lambda a:sum(x['seconds'] for x in a)*1000
 if pack:
  assert len(rows)==5 and len(warm)==1 and rows[2]['phase']=='first8' and rows[3]['phase']=='batch' and rows[2]['n']==8
  current=rows[3]['items'];stats=[rows[3]]
  assert rows[3]['n']==len(current)
  first=firsttoken=0
  retry=rows[3]['fallbacks']
  alignment=1000*rows[3]['alignment']
  latency=[y['ready']*1000 for y in current]
 elif live:
  assert len(warm)>0
  current=stats=[x for x in rows if x['phase']=='update']
  first=firsttoken=alignment=0
  retry=sum(x['fallback']for x in current)
  latency=[x['seconds']*1000 for x in current]
 else:
  assert len(warm)==8
  current=stats=[x for x in rows if x['phase']in ('measured','qa','pilot')]
  first=warm[0]['seconds']*1000
  firsttoken=st.median(x['ttft']*1000 for x in current)
  alignment=sum(x['stages'].get('align',0)*1000 for x in current)
  retry=sum(int(x['stages'].get('overflow',0))for x in current)
  latency=[x['seconds']*1000 for x in current]
 assert current and all(x['seconds']>0 and math.isfinite(x['seconds'])for x in stats+warm)
 assert all(t>0 and math.isfinite(t) for t in latency)
 expected={x['id']:x for x in manifest}
 assert len(expected)==len(manifest)
 def sequence():
  for row in manifest:
   n=row['frames']
   if live:
    step,limit=(16000,96000)if task.startswith('live1s')else(32000,224000)
    n=min(limit,n)
    cuts=list(range(step,n+1,step))
    if n-(cuts[-1] if cuts else 0)>=8000:cuts.append(n)
    for i in cuts:yield row['id'],i
   else:yield row['id'],n
 def frame(x):return x['frames']if 'frames'in x else round(x['audio']*16000)
 assert sorted(sequence())==sorted((x['id'],frame(x))for x in current)
 info=[]
 for x,ms in zip(current,latency):
  c=expected[x['id']]
  if not live:assert x['sha']==c['sha256'] and x['lang']==c['lang']
  if pack or live:
   text=x['textSha']
   words=x.get('wordsSha','');ctc=x.get('ctcSha','')
   count=x.get('words',0)
  else:
   text=hashlib.sha256(x['text'].encode()).hexdigest()
   words=digest(x['words']);ctc=digest(x['ctc'])
   count=len(x['words'])
   assert len(x['labels'])==count
   assert all(all(math.isfinite(t)for t in pair)for pair in x['words'])
  empty=bool(x.get('empty',not x.get('text')))if not live else x['count']==0
  missing=not live and not empty and not count
  flags=['truncated','note','order','bounds']
  info.append(dict(id=x['id'],pcm=c['sha256'],lang=c['lang'],frames=frame(x),tokens=x['count'],
             words=count,ids=x['idsSha'],text=text,labels=x.get('labelsSha',''),times=words,ctc=ctc,empty=int(empty),
             missing=int(missing),flag=int(any(x.get(f) for f in flags)),latency_ms=ms,ttft_ms=x.get('ttft',0)*1000,
             align_ms=x.get('stages',{}).get('align',0)*1000,accepted=x.get('accepted',0),reset=int(x.get('fallback',False))))
 load=rows[1]['seconds']*1000
 assert load>=0
 n=len(info)
 process=dict(n=n,tokens=sum(t['tokens'] for t in info),empty=sum(t['empty']for t in info),missing=sum(t['missing']for t in info),
   flagged=sum(t['flag']for t in info),retry=retry,load_ms=load,first_ms=first,start_ms=load+first if first else 0,
   warmup_ms=elapsed(warm),load_and_warm_ms=load+elapsed(warm),run_ms=elapsed(stats),cpu_ms=1000*sum(v['cpu']for v in stats),
   peak_MiB=max(x['status']['peak']for x in rows)/1048576,end_MiB=rows[-1]['status']['footprint']/1048576,
   ttft_ms=firsttoken,alignment_ms=alignment,latency_p50_ms=st.median(latency),latency_p95_ms=quantile(latency,.95))
 return process,info
def masking(folder,root,heat,destination):
 spec=openjson(folder/'design.json')
 study=spec['name']
 device=spec['platform']
 out=Path(destination);out.mkdir(parents=True)
 processes=[];clips=[];seen=set()
 for b,bl in enumerate(spec['blocks']):
  results=openjson(folder/f'block{b:02}.json')
  assert [x['code']for x in results]==list(bl['order'])
  task=bl['task']
  for i,x in enumerate(results):
   f=folder/x['receipt']
   assert x['valid'] and f.is_file() and sha(f)==x['hash'] and x['receipt']not in seen
   seen.add(x['receipt'])
   meta=dict(device=device,study=study,suite=task,block=b,position=i,code=x['code'])
   p,c=normalize(lines(f),expect(root,task),task,heat)
   processes.append(dict(**meta,**p))
   clips.extend(dict(**meta,**r)for r in c)
 write(out/'design.json',spec)
 export(out/'process.csv',processes)
 export(out/'per-clip.csv',clips)

