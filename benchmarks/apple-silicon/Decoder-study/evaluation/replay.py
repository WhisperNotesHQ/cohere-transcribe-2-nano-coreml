"""Reproduce a prespecified balanced trial on a Mac with the locally compiled binary."""
from pathlib import Path
import sys,os,subprocess as sp,argparse,platform
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'compare6'))
from paired_plan import *
from mask import expect
from run_mac import execute,finish,stop
def main(a):
 assert __debug__ and platform.system()=='Darwin' and platform.machine()=='arm64'
 os.umask(0o077)
 data=a.input.resolve();dst=a.session.resolve()
 assert dst!=data and not dst.is_symlink()
 dst.mkdir(parents=True,exist_ok=True)
 spec=base/'plans'/('M5-'+a.plan+'.json')
 study=openjson(spec)
 assert study['platform']=='M5'
 studies={v[0]:v[1:]for v in study['runs']}
 assert len(studies)==len(study['runs'])
 tag=a.name;task,arms,cool=studies[tag]
 assert tag.isalnum() and cool==0
 program=data/'bin/Compare'
 src=base/'kit/environment.swift'
 sampler=dst/'Monitor'
 stop(dst)
 if not sampler.exists():
  sp.run(['xcrun','swiftc','-O','-j','2','-module-cache-path',data/'modules',src,'-o',sampler],check=True)
  write(dst/'Monitor.json',dict(source=sha(src),binary=sha(sampler)))
 assert openjson(dst/'Monitor.json')==dict(source=sha(src),binary=sha(sampler))
 local=openjson(data/'local.json')
 assert local['binary']==sha(program) and local['inputs']==sha(data/'whitelist.json')
 assert local['sources']=={f.name:sha(f)for f in sorted((base/'Sources').glob('*.swift'))}
 ctx=dict(binary=sha(program),inputs=sha(data/'whitelist.json'),heat=a.thermal,local=sha(data/'local.json'),plan=sha(spec),
        sampler=sha(sampler),scripts={p.name:sha(p)for p in sorted((base/'compare6').glob('*.py'))})
 schedule,key=plan(study['seed'],'M5',tag,task,arms,ctx)
 for bl in schedule['blocks']:
  assert expect(data,bl['task'])
 folder=dst/tag
 emit(folder,schedule,key)
 execute(folder,program,data,sampler,'M5',tag,ctx)
 finish(folder,data,a.thermal)
 print('Public output is in the masked subfolder. Other files contain private local measurements.')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('input',type=Path)
 p.add_argument('session',type=Path)
 p.add_argument('plan',choices=['final','ablation'])
 p.add_argument('name')
 p.add_argument('--thermal',type=int,choices=[0,1],default=0,help='Pin the thermal state. 0 nominal, 1 fair.')
 main(p.parse_args())
