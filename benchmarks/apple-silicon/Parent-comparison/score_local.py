"""Run a local QA cohort and score using local references. No network."""
from pathlib import Path
import sys,os,argparse,subprocess,json,itertools,hashlib
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from audit import check_table,CORE,WIDE,PAIRS,transcription,timing,stress,shifts,emit
from paired import readcsv
from quality import score,word_boundaries,status,summarize_text,summarize_timing
def load(p):return json.loads(p.read_bytes())
def local(root,dest,suite,arm,expected):
 out=dest/(suite+arm+'.jsonl')
 cmd=[str(root/'NanoRunner'),str(root),arm,suite,str(out),str(expected)]
 subprocess.run(cmd,check=True)
 events=list(map(json.loads,out.read_bytes().splitlines()))
 assert events[0]['phase']=='begin'and events[-1]['phase']=='complete'
 assert events[0]['tag']==arm and events[0]['suite']==suite
 assert all(x['status']['thermal']==expected and not x['status']['low']for x in events)
 base=load(root/'data/items.json')
 if suite=='quality':
  batch=sum([load(root/('refs/qa%02d.json'%j))for j in range(17)],[])
 elif suite=='extra':
  batch=sum([load(root/('compare/twin/inputs/f%02d.json'%j))for j in range(20)],[])
 elif suite=='smoke':batch=base
 else:batch=load(root/('compare/twin/inputs/'+suite+'.json'))
 phase={'quality':'qa','smoke':'measured'}.get(suite,suite)
 return check_table(events,batch,phase)
if __name__=='__main__':
 os.umask(0o077)
 assert __debug__
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('root',type=Path);p.add_argument('destination',type=Path)
 p.add_argument('suite',choices=['timing','quality','extra','stress','drift','smoke'])
 p.add_argument('arms',help='One arm, e.g. A, or two or more, e.g. ABGT')
 p.add_argument('--thermal',type=int,choices=[0,1],default=0)
 q=p.parse_args()
 assert q.arms and len(set(q.arms))==len(q.arms) and set(q.arms)<=set('ABCDRSELFPYTGIJ')
 dest=q.destination;root=q.root.resolve();suite=q.suite
 dest.mkdir(exist_ok=False,parents=True)
 ext=root/'private'
 if suite in ['quality','extra','stress']:refs=load(ext/'refs.json')
 if suite=='timing':mf=load(ext/'intervals.json')
 dataset={'local':{a:local(root,dest,suite,a,q.thermal)for a in q.arms}}
 if suite=='timing':
  timing(dataset,dest,mf,q.arms)
 elif suite in ('quality','extra'):
  items={x['id']:x for x in readcsv(here/'samples.csv')}
  if len(q.arms)>1:
   transcription(dataset,dest,refs,list(items.values()),list(itertools.combinations(q.arms,2)))
  else:
   scores=[]
   for a,ev in dataset['local'].items():
    for raw in ev:
     k=raw['id'];lang,ref=refs[k];sample=items[k]
     result=score(raw,ref,sample['group'])
     assert result['normalized_sha256']==sample['text_sha256'] and raw['sha']==sample['pcm_sha256']
     scores.append(dict(device='local',arm=a,**result))
   emit(dest,'scores',scores);emit(dest,'errors',summarize_text(scores))
 elif suite=='stress':stress(dataset,dest,load(root/'data/items.json'),refs)
 elif suite=='drift':shifts(dataset,dest)
 else:
  for a,ev in dataset['local'].items():
   assert len(ev)==8 and all(not(x['order']or x['truncated']or x['bounds']or x['note'])and x['words']and x['text'].strip()for x in ev)
   print(a,'completed',len(ev),'clips')
 print('Local raw logs include transcripts. Keep them private.')
