"""Prepare an offline run. Requires local copies of both public parents. No downloads or uploads."""
import sys,os,shutil,subprocess as sp,argparse,platform
from pathlib import Path
base=Path(__file__).resolve().parents[1]
sys.path[0:0]=[str(base/'compare6'),str(base/'kit')]
from paired_plan import *
from build import models
from prepare import speech,pcm,save,data
from normalizer import units
from long.long_inputs import data as assemble_long
assert __debug__
def graph(folder,root,side):
 source=base/'templates'/side
 d=root/'compare/twin/search/inputs'
 d.mkdir(parents=True,exist_ok=True)
 for name in ('design','options','roster','planes'):
  save(d/(name+'.json'),(source/(name+'.json')).read_bytes())
 model=folder/'Frontier.mlpackage'
 graph_path=Path('Data/com.apple.CoreML')
 for f in [Path('Manifest.json'),graph_path/'model.mlmodel']:
  save(model/f,(source/'Frontier.mlpackage'/f).read_bytes())
 k=source/'assets.json'
 expected=openjson(k)
 assert sha(model/graph_path/'model.mlmodel')==expected['spec']
 orig=root/'data/model/NanoDecoderStep.mlmodelc/weights/weight.bin'
 assert sha(orig)==expected['weights']=='3117ac87ef64128f80d73f519bd2e2f0238086989f8740f491d21bfa76a5bbed'
 target=model/graph_path/'weights/weight.bin'
 target.parent.mkdir()
 with orig.open('rb')as src,target.open('xb')as out:shutil.copyfileobj(src,out,1<<20)
 assert sha(target)==expected['weights']
 sp.run(['xcrun','coremlcompiler','compile',model,d],check=True)
 assert (d/'Frontier.mlmodelc/model.mil').is_file()
 assert sha(d/'Frontier.mlmodelc/weights/weight.bin')==expected['weights']
 return d
def inputs(out,audio,group,transcripts):
 assert group in ('confirm','dev')
 spec=openjson(base/'sets'/(group+'.json'))
 manifest={x['id']:x for x in table(base/'sets/sources.csv')if x['group']==group}
 assert set(manifest)=={v['id'] for v in spec}
 assert len(spec)==(224 if group=='confirm'else 56)
 refs=openjson(audio/'transcripts.json') if (audio/'transcripts.json').is_file()else None
 labels={}
 for v in spec:
  ident=v['id'];s=manifest[ident];lang=v['lang']
  assert v['file']==ident+'.pcm' and v['sha256']==s['pcm_sha256'] and v['ref']==s['text_sha256']
  p=audio/(v['sha256']+'.pcm')
  wav=audio/(v['sha256']+'.wav')
  original=Path(s['source'])
  assert len(original.parts)==2 and '..'not in original.parts and not original.is_absolute()
  if p.is_file():b=p.read_bytes()
  elif wav.is_file():b=pcm(wav.read_bytes())
  else:b=pcm((audio/original).read_bytes())
  assert len(b)==v['frames']*2 and hashlib.sha256(b).hexdigest()==v['sha256']
  save(out/v['file'],b)
  if refs is not None:
   r=refs[ident]
   assert isinstance(r,str)
   ref=(''if lang in ('zh','ja','ko')else' ').join(units(r,lang))
   assert hashlib.sha256(ref.encode()).hexdigest()==v['ref']
   labels[ident]=[lang,r]
 if labels:data(transcripts/(group+'.json'),labels)
 if group=='confirm':
  data(out/'confirm.json',spec)
  for j in range(8):data(out/('confirm%d.json'%j),spec[j*28:(j+1)*28])
 else:
  data(out/'stressPilot.json',spec)
  data(out/'live.json',spec[:14])
def compile_swift(root,device):
 mobile=device=='A14'
 sdk='iphoneos' if mobile else 'macosx'
 sysroot=sp.check_output(['xcrun','--sdk',sdk,'--show-sdk-path'],text=True).strip()
 target='arm64-apple-ios18.0' if mobile else 'arm64-apple-macosx15.0'
 name='WNSpeed' if mobile else 'Compare'
 folder=root/'bin'
 folder.mkdir(exist_ok=True)
 out=folder/name
 assert not out.exists()
 sp.run(['xcrun','--sdk',sdk,'swiftc','-parse-as-library','-O','-whole-module-optimization',
  '-j','2','-swift-version','5','-target',target,'-sdk',sysroot,'-module-cache-path',root/'modules',
  *sorted((base/'Sources').glob('*.swift')),'-o',out],check=True)
 return out
def seal(root,sample,exe):
 assets={str(p.relative_to(sample)):sha(p)for p in sorted(sample.rglob('*'))if p.is_file()}
 write(root/'whitelist.json',assets)
 write(root/'local.json',dict(binary=sha(exe),inputs=sha(root/'whitelist.json'),
   sources={f.name:sha(f) for f in sorted((base/'Sources').glob('*.swift'))}))
def prepare(args):
 assert platform.system()=='Darwin'and platform.machine()=='arm64'
 root=args.output.resolve()
 root.mkdir(parents=True,exist_ok=False)
 speech(root,args.audio,False)
 models(root,args.wn_zip,args.typealias_dir,only_int8=True)
 sample=graph(root/'packages',root,args.device)
 if args.confirm:inputs(sample,args.confirm,'confirm',root/'private')
 if args.dev:inputs(sample,args.dev,'dev',root/'private')
 if args.short:
  from short_inputs import prepare_short
  data(sample/'short.json',prepare_short(args.short,sample))
 if args.long:
  full=assemble_long(base/'kit/long',args.long,sample)
  data(sample/'long.json',full)
 exe=compile_swift(root,args.device)
 seal(root,sample,exe)
 print('Ready',args.device,sha(exe))
if __name__=='__main__':
 os.umask(0o077)
 p=argparse.ArgumentParser(description=__doc__)
 for k in ['output','audio','wn_zip','typealias_dir']:p.add_argument(k,type=Path)
 for k in ['--confirm','--long','--dev','--short']:p.add_argument(k,type=Path)
 p.add_argument('--device',choices=['M5','A14'],default='M5')
 prepare(p.parse_args())
