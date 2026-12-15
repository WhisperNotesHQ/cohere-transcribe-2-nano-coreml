"""Portable local reproduction of one four-way process comparison, with physical-environment checks."""
import argparse
from pathlib import Path
import sys,os,json,hashlib,shutil,statistics as stat,time,threading,subprocess as sp
assert __debug__
os.umask(0o077)
home=Path(__file__).resolve().parent
sys.path.insert(0,str(home))
from paired import writecsv,report
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("root",type=Path)
parser.add_argument("study",choices=("ABGT","ABRS","SELF","FPYT"))
parser.add_argument("destination",type=Path)
parser.add_argument("--thermal",choices=(0,1),type=int,default=0,help="0 nominal or 1 fair. Choose before running. Do not artificially heat the machine.")
parser.add_argument("--long",type=Path,metavar="WAV",help="Replay the 33-window English diagnostic on a separate input folder. Use ABGT.")
args=parser.parse_args()
r=b=args.root.resolve()
def check():
 if (dest/'PAUSE').exists():raise RuntimeError('PAUSE file found')
suite='bench';arms=args.study
dest=args.destination.resolve()
series=arms
seq=[''.join(arms[int(k)]for k in row)for row in ['0132','1203','2310','3021','3021','2310','1203','0132']]
dest.mkdir(parents=True)
phase='measured'
if args.long:
 if arms!='ABGT':parser.error('--long requires ABGT')
 from long.long_inputs import data
 from long.local import summarize,verify
 r=dest/'long-root'
 batch=data(home/'long',args.long,r/'compare/twin/inputs')
 for k in ('data','compare/pinned'):
  assert (b/k).is_dir()
  (r/k).symlink_to(b/k,target_is_directory=True)
 suite=phase='extra'

def dump(f,v):
 with f.open('x') as fp: json.dump(v,fp,indent=1)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def msg(*a):print(time.strftime('%T'),*a,flush=True)
def items(p):return [json.loads(x) for x in p.read_bytes().splitlines()]
tgt=args.thermal
dump(dest/'plan.json',dict(time=time.time(),series=series,task=suite,sha=digest(Path(__file__)),design=digest(home/'PROTOCOL.md'),build='local',binHash=digest(b/'NanoRunner'),sources={p.name:digest(p)for p in sorted((home/'Sources').glob('*.swift'))},thermal=tgt,seq=seq,hf=json.loads((home/'pins.json').read_bytes())['typealias']['revision']))
smp=dest/'sampler'
sp.run(['xcrun','swiftc','-O','-j','2',home/'environment.swift','-o',smp],check=True)
assert smp.is_file()
samples=[]
def take():
 with (dest/'env.jsonl').open('x') as f:
  for l in pipe.stdout:
   f.write(l);f.flush();samples.append(json.loads(l))
def cond(e):
 return e['idle_pct']!=None and e['pressure_level']==1 and not e['lowPower'] and e['thermal']==tgt and e['swapouts_delta']==0 and .45<=e['interval_s']<=1.6
def vals(s):return [] if not s else [stat.median(i[k] for i in s) for k in ['idle_pct','load1','compressed_MiB']]
def gate(refs):
 t=time.monotonic()
 while time.monotonic()-t<(38 if refs else 380):
  check()
  assert pipe.poll()==None
  ss=samples[-5:]
  if len(ss)==5 and all(map(cond,ss)):
   v=vals(ss)
   if v[0]>=42 and v[1]<=10 and min(s['idle_pct'] for s in ss)>=25 and all(all(abs(x-y)<=tol for x,y,tol in zip(v,prev,[8,3,512])) for prev in refs):return ss
  time.sleep(.29)
 return None
def append(x):
 with (dest/'attempts.jsonl').open('a') as f:f.write(json.dumps(x,sort_keys=True)+'\n')
def one(tag,name,ref):
 ss=gate(ref)
 if not ss:
  append(dict(tag=tag,name=name,valid=False,reason='no match in %d s'%(38 if ref else 380)))
  return False
 assert shutil.disk_usage(dest).free>256*1024**2
 path=dest/(name+'.jsonl')
 msg(name,'go',*[round(x,1) for x in vals(ss)])
 start=time.monotonic()
 with (dest/(name+'.log')).open('x') as f:
  code=sp.run(['/usr/bin/sandbox-exec','-p','(version 1)(allow default)(deny network*)',b/'NanoRunner',r,tag,suite,path,str(tgt)],timeout=1260,stdout=f,stderr=sp.STDOUT).returncode
 end=time.monotonic()
 last=samples[-1]['seq']
 while samples[-1]['seq']==last and time.monotonic()-end<3:time.sleep(.1)
 until=samples[-1]['seq']
 assert until>last
 series=[i for i in samples if ss[-1]['seq']<i['seq']<=until]
 arr=items(path) if path.exists() else []
 if code or not arr or arr[-1].get('phase')!='complete':
  if not (arr and arr[-1].get('message')=='Failure(note: "thermal")'):
   raise ValueError((name,code,'local log in destination'))
 ok=bool(arr) and bool(series) and code==0 and all(map(cond,series)) and all(i.get('status',{}).get('thermal',tgt)==tgt and not i.get('status',{}).get('low',False) for i in arr)
 if args.long and ok:verify(arr,batch)
 if suite=='bench' and ok:
  assert all(not i['bounds'] and not i['order'] and i['labels'] and i['words'] for i in arr if i['phase']=='measured')
  assert len([i for i in arr if i['phase']=='measured'])==8
  assert all(i['words'] and i['text'].strip() and not i['note'] and not i['truncated'] for i in arr if i['phase']=='measured')
 agg={k:round(sum(i['seconds'] for i in arr if i['phase']==k),5) for k in ['load',phase]}
 append(dict(name=name,tag=tag,valid=ok,env=[ss[0]['seq'],ss[-1]['seq'],until],wall=end-start,pre=vals(ss),during=vals(series),sha=digest(path),duration=agg))
 msg(name,'ok' if ok else 'env',agg)
 if ok:ref.append(vals(ss))
 return ok
pipe=sp.Popen([smp],stdout=sp.PIPE,text=True)
try:
 thread=threading.Thread(target=take,daemon=True);thread.start()
 for i,block in enumerate(seq):
  for attempt in range(16):
   ref=[];names=[]
   for k,key in enumerate(block):
    name='%02d-%d-%d-%s'%(i,attempt,k,key)
    names.append(name)
    if not one(key,name,ref):break
   else:
    dump(dest/('block%02d.json'%i),names)
    break
   time.sleep(9)
  else:raise TimeoutError((i,block))
finally:
 pipe.terminate();pipe.wait();thread.join(2)
msg('done',suite)

if args.long:
 summarize(dest,seq,batch)
 sys.exit()
def process(records):
 loads=[y['seconds']for y in records if y['phase']=='load'];assert len(loads)==1
 v=[y for y in records if y['phase']=='measured'];w=[y for y in records if y['phase']=='warm']
 assert len(v)==8 and [x['sha']for x in v]==[x['sha']for x in w]==[x['sha256']for x in json.loads((r/'data/items.json').read_bytes())]
 assert all(not any(x[k] for k in ['bounds','order','note','truncated']) and x['text'].strip()and x['words'] for x in v+w)
 loadms=loads[0]*1000;firstms=w[0]['seconds']*1000
 firstpass=sum(x['seconds']for x in w)*1000
 peak=next(x['status']for x in records if x['phase']=='primary')
 summary=dict(load_ms=loadms,first_ms=firstms,startup_ms=loadms+firstms,first_pass_ms=firstpass,startup_8_ms=firstpass+loadms,
     warm_8_ms=1000*sum(x['seconds']for x in v),first_token_median_ms=stat.median(x['ttft']for x in v)*1000,
     first_token_short_ms=stat.median(x['ttft']for x in v if x['audio']<6)*1000,first_token_long_ms=stat.median(x['ttft']for x in v if x['audio']>=6)*1000,
     align_ms=1000*sum(x['stages']['align']for x in v),cpu_ms=1000*sum(x['cpu']for x in v),peak_MiB=peak['peak']/1048576,footprint_MiB=peak['footprint']/1048576)
 for key,out in [('encoder','encoder'),('prefill','prefill'),('decoder','decode'),('mel','mel')]:
  summary[out+'_ms']=1000*sum(x['stages'][key]for x in v)if key in v[0]['stages']else''
 return summary

proc=[]
for i,expected in enumerate(seq):
 codes=json.loads((dest/('block%02d.json'%i)).read_bytes())
 assert len(codes)==4
 for pos,(tag,code)in enumerate(zip(expected,codes)):
  rows=items(dest/(code+'.jsonl'))
  assert rows[0]['tag']==tag
  proc.append(dict(device='local',study=arms,block=i,position=pos,arm=tag,**process(rows)))
writecsv(dest/'process.csv',proc)
for row in report(dest):
 if row['primary']:
  print(row['reference'],row['arm'],'paired time saved %.2f%%'%row['relative_saving_pct'],row['wins'],'of 8')
