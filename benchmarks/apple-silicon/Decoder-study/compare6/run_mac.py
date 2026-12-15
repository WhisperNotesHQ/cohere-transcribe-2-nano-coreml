"""Reproduce balanced macOS trials with input/output separated from timing and all environmental rejections retained."""
import sys,subprocess as sp,os,shutil,threading,time,statistics as st
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from paired_plan import *
from mask import normalize,expect,masking
def cond(m,t):
 return (m['idle_pct']is not None and m['pressure_level']==1 and not m['lowPower']and m['thermal']==t
         and m['swapouts_delta']==0 and .45<=m['interval_s']<=1.6)
def metrics(data):return [st.median(x[k]for x in data)for k in ['idle_pct','load1','compressed_MiB']]
def permit(d,earlier,temp):
 if len(d)!=5 or not all(cond(x,temp)for x in d):return False
 z=metrics(d)
 return (z[0]>=42 and z[1]<=10 and min(t['idle_pct'] for t in d)>=25 and
     all(all(abs(a-b)<=tol for a,b,tol in zip(z,w,[8,3,512]))for w in earlier))
def stop(folder):
 for d in (folder,*folder.parents,Path.cwd(),*Path.cwd().parents):
  if (d/'PAUSE').exists():raise RuntimeError('PAUSE')
 for p in os.environ.get('LAB_STOP_MARKERS','').split(os.pathsep):
  if p and Path(p).exists():raise RuntimeError('PAUSE')
 if shutil.disk_usage(folder).free < int(os.environ.get('LAB_MIN_MIB','1024'))*2**20:raise RuntimeError('disk')
def execute(folder,program,root,sampler,platform,name,context):
 spec,key=preflight(context,folder,platform,name)
 if (folder/'measured.json').exists():return
 assert context['binary']==sha(program) and context['inputs']==sha(root/'whitelist.json')
 d=root/'compare/twin/search/inputs'
 assert openjson(root/'whitelist.json')=={str(p.relative_to(d)):sha(p) for p in sorted(d.rglob('*'))if p.is_file()}
 temp=context['heat'];assert temp in (0,1)
 envfile=folder/('env.'+str(time.time_ns())+'.jsonl')
 blockmeta=folder/'attempts.jsonl'
 samples=[]
 proc=sp.Popen([sampler],stdout=sp.PIPE,text=True)
 def sampler_thread():
  with envfile.open('x')as stream:
   for line in proc.stdout:
    stream.write(line);stream.flush();samples.append(json.loads(line))
 t=threading.Thread(target=sampler_thread,daemon=True);t.start()
 def gate(previous,last):
  until=time.monotonic()+(38 if previous else 380)
  while time.monotonic()<until:
   stop(folder)
   assert proc.poll() is None and t.is_alive()
   s=samples[-5:]
   if s and s[0]['seq']>last and permit(s,previous,temp):return s
   time.sleep(.28)
  return None
 latest=-1
 try:
  for block,entry in enumerate(spec['blocks']):
   f=folder/f'block{block:02}.json'
   task=entry['task']
   if f.exists():
    check=openjson(f);assert ''.join(x['code']for x in check)==entry['order']
    assert all(x['valid']and sha(folder/x['receipt'])==x['hash'] for x in check)
    continue
   manifest=expect(root,task)
   for retry in range(18):
    label=f'{block:02}-{retry:02}'
    if list(folder.glob(label+'-*')):continue
    rec=[];pre=[]
    for j,code in enumerate(entry['order']):
     stop(folder)
     n=f'{label}-{j}-{code}'
     path=folder/(n+'.jsonl')
     mode=key['map'][code]
     b=dict(block=block,attempt=retry,position=j,code=code,task=task,env=envfile.name)
     window=gate(pre,latest)
     if not window:
      append(blockmeta,dict(**b,valid=False,reason='precondition'))
      write(folder/(n+'-precondition.json'),dict(**b,valid=False))
      report(n,'environment did not match');break
     report(name,n,'launch',*map(lambda x:round(x,1),metrics(window)))
     started=time.monotonic()
     with (folder/(n+'.log')).open('x')as log:
      rc=sp.run(['/usr/bin/sandbox-exec','-p','(version 1)(allow default)(deny network*)',program,root,mode,task,path,str(temp)],
            timeout=1260,stdout=log,stderr=sp.STDOUT).returncode
     end=time.monotonic();last=samples[-1]['seq']
     while samples[-1]['seq']==last and time.monotonic()-end<3:time.sleep(.05)
     latest=samples[-1]['seq'];assert latest>last
     within=[s for s in samples if window[-1]['seq']<s['seq']<=latest]
     rows=lines(path)if path.exists() else []
     complete=rc==0 and bool(rows) and rows[-1]['phase']=='complete'
     failed=not complete and (not rows or rows[-1].get('message')!='Failure(note: "thermal")')
     ok=complete and bool(within)and all(cond(x,temp)for x in within)and all(x['status']['thermal']==temp and not x['status']['low']for x in rows)
     row=dict(**b,valid=ok,receipt=path.name,hash=sha(path)if rows else '',wall_s=end-started,
        span=[window[0]['seq'],window[-1]['seq'],latest],before=metrics(window),during=metrics(within)if within else [],
        reason=('complete' if ok else 'process' if failed else 'environment'),exit=rc)
     append(blockmeta,row)
     if failed:raise RuntimeError((n,'failed without thermal signal',rc,rows[-1].get('message','')[:100] if rows else 'missing'))
     if not ok:report(n,'stopped on environment');break
     assert rows[0]['mode']==task+mode
     normalize(rows,manifest,task,temp)
     pre.append(metrics(window))
     rec.append(row)
    else:
     write(f,rec)
     report(name,'block',block,'complete')
     break
    time.sleep(9)
   else:raise TimeoutError(block)
 finally:
  proc.terminate();proc.wait();t.join(2)
  assert not t.is_alive()
 if all((folder/f'block{i:02}.json').exists()for i in range(8)):
  write(folder/'measured.json',{p.name:sha(p) for p in sorted(folder.glob('*.json*'))})
def finish(folder,root,heat):
 out=folder/'masked'
 if not out.exists():masking(folder,root,heat,out)
 if not (out/'scored.json').exists():
  sp.run([sys.executable,'-ISB',here/'score.py','score',out],check=True)
 if not (out/'revealed').exists():
  sp.run([sys.executable,'-ISB',here/'score.py','reveal',out,folder/'key.json'],check=True)
 sp.run([sys.executable,'-ISB',here/'score.py','verify',out],check=True)

