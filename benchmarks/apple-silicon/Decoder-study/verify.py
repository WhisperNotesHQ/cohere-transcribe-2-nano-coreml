"""Recompute all released tables without access to model weights, recordings or text."""
from pathlib import Path
import sys,os,hashlib,re
root=Path(__file__).resolve().parent
sys.path[:0]=[str(root/'compare6'),str(root/'evaluation')]
from paired_plan import openjson,sha,table,plan
import audit_trials,fidelity,interactions
assert __debug__, 'Assertions must be enabled'
def files():
 expected={}
 for line in (root/'CHECKSUMS').read_text().splitlines():
  h,key=line.split('  ',1)
  assert re.fullmatch('[0-9a-f]{64}',h) and key not in expected
  expected[key]=h
 actual={}
 for f in root.rglob('*'):
  assert not f.is_symlink(),f
  if f==root/'CHECKSUMS'or not f.is_file() or f.name=='.DS_Store' or '__pycache__'in f.parts:continue
  actual[f.relative_to(root).as_posix()]=sha(f)
 assert expected==actual, sorted(set(expected.items())^set(actual.items()))[:4]
 print('File checksums verified',len(actual))
def verify():
 files()
 sys.path.insert(0,str(root))
 import pilot
 pilot.check(root/'discovery')
 folder=root/'plans'
 stamp=folder/'activation.json'
 frozen=openjson(stamp)
 assert frozen['sources']==sha(root/'source.sha256')
 for row in (root/'source.sha256').read_text().splitlines():
  h,f=row.split('  ',1)
  assert f.startswith('src/')and Path(f).name==f[4:]
  assert sha(root/'Sources'/f[4:])==h
 for name,digest in frozen['pinned'].items():
  path=Path(name)
  if path.parts[0]in ('compare6','evaluation'):f=root/path
  elif path.parts[0]=='frozen'and path.suffix=='.json':
   f=(folder if name.endswith('-final.json') else root/'sets')/path.name
  elif name=='frozen/sources.csv':f=root/'sets/sources.csv'
  elif name=='results/pilot24.csv':f=root/'discovery/pilot24.csv'
  elif name.endswith('/masked/scored.json'):
   f=root/'discovery'/path.parts[-3]/'scored.json'
  elif name=='PLAN.md':f=root/'plans'/name
  elif path.parts[0]=='tools':continue # machine-specific launch code is represented only by hashes
  else:raise ValueError(name)
  assert sha(f)==digest,name
 for q in sorted((root/'discovery').iterdir()):
  if q.is_dir():audit_trials.check(q)
 for side in ('M5','A14'):
  data=root/'results'/side
  config=frozen['configs'][side]
  t=root/'templates'/side
  assert openjson(t/'assets.json')==dict(spec=config['spec'],weights=frozen['weights'])
  assert sha(t/'Frontier.mlpackage/Data/com.apple.CoreML/model.mlmodel')==config['spec']
  assert all(sha(t/k)==h for k,h in config['options'].items())
  names=[]
  for phase in ('final','ablation'):
   p=folder/(side+'-'+phase+'.json')
   meta=openjson(p)
   assert meta['platform']==side and meta['kind']==phase and meta['version']=='W6'
   if phase=='ablation':assert names==meta['after']
   for name,suite,arms,cool in meta['runs']:
    assert name not in names
    names.append(name)
    study=data/name
    z=openjson(study/'study.json')
    assert z['kind']==phase and z['plan']==sha(p) and z['cool_s']==cool
    assert z['activation']==sha(stamp) and z['program']==config['binary']
    assert z['source']==frozen['sources'] and z['inputs']==sha(root/'sets/confirm.json')
    assert z['protocol']==sha(folder/'PLAN.md') and z['temperature']==int(side=='M5')
    assert z['code']=={k.name:sha(k)for k in (root/'compare6').glob('*.py')}
    assert openjson(study/'design.json')==plan(meta['seed'],side,name,suite,arms,{})[0]
    audit_trials.check(study)
  assert set(names)=={p.name for p in data.iterdir()if p.is_dir()}
  interactions.main(data,'check')
  fidelity.check(root/'quality'/side,data/'Transfer',root/'sets/confirm.json')
 import tails,report
 assert tails.document(root)==(root/'TAILS.md').read_text()
 assert report.document(root)==(root/'TABLES.md').read_text()
 print('Recomputed all study tables from exported measurements')
if __name__=='__main__':verify()
