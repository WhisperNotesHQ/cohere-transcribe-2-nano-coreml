"""Reduce a single 33-window run. This checks speed and integrity. ASR quality requires transcripts."""
from pathlib import Path
import json,hashlib,sys
from .long_stats import estimates
from paired import writecsv
def verify(rows,batch):
 valid=[x for x in rows if x['phase']=='extra']
 assert len(valid)==len(batch)==33
 assert all((r['id'],r['sha'],r['lang'])==(spec['id'],spec['sha256'],spec['lang'])for r,spec in zip(valid,batch))
 assert all(x['text'].strip() and x['words']and x['labels']and len(x['labels'])==len(x['words']) and not any(x[k]for k in ('order','bounds','note','truncated'))for x in valid)
 return valid
def summarize(dest,sequence,batch):
 windows=[];process=[]
 for block,arms in enumerate(sequence):
  names=json.loads((dest/('block%02d.json'%block)).read_bytes())
  assert len(names)==len(arms)==4
  for j,(name,c)in enumerate(zip(names,arms)):
   events=list(map(json.loads,(dest/(name+'.jsonl')).read_bytes().splitlines()))
   part=verify(events,batch)
   assert events[0]['tag']==c and events[-1]['phase']=='complete'
   meta=dict(device='local',block=block,position=j,arm=c)
   for i,(x,m)in enumerate(zip(part,batch)):
    windows.append(dict(**meta,idx=i,frames=m['frames'],pcm_sha256=m['sha256'],wall_ms=x['seconds']*1000,cpu_ms=x['cpu']*1000,align_ms=x['stages']['align']*1000,
     tokens=x['count'],words=len(x['words']),text_sha256=hashlib.sha256(x['text'].encode()).hexdigest()))
   duration=1000*sum(x['seconds']for x in part)
   first=1000*part[0]['seconds']
   process.append(dict(**meta,wall_ms=duration,cpu_ms=1000*sum(x['cpu']for x in part),align_ms=1000*sum(x['stages']['align']for x in part),peak_MiB=events[-1]['status']['peak']/1048576,first_window_ms=first,tail_32_ms=duration-first))
 writecsv(dest/'windows.csv',windows)
 writecsv(dest/'process.csv',process)
 results=list(estimates(dest))
 writecsv(dest/'contrasts.csv',results)
 for e in results:
  if e['metric']=='wall_ms':print(e['reference']+e['arm'],'paired time saved %.2f%%'%e['relative_saving_pct'],e['wins'],'of 8')
