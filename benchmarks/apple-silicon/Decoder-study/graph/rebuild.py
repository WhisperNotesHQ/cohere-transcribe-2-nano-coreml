"""Rebuild both benchmark package specifications from the WN zip. Always verify against the measured graph."""
from pathlib import Path
import sys,os,json,hashlib,copy,zipfile,argparse
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import generate, persistent
from transplant import refs,transplant
from shapes_lane import resize,cross_state
from pin import Model_pb2
assert __debug__
def sha(b):return hashlib.sha256(b).hexdigest()
def read(path):return json.loads(path.read_bytes())
def serial(obj):return obj.SerializeToString(deterministic=True)
def take(stock,description,key):
 return copy.deepcopy(next(x for x in stock.description.functions if x.name==description)),copy.deepcopy(stock.mlProgram.functions[key])

def load_wn(archive):
 pins=read(root.parent/'kit/pins.json')['wn']['model']
 with zipfile.ZipFile(archive) as z:
  def get(name):
   key='NanoDecoderStep.mlpackage/'+name
   b=z.read('cohere-transcribe-2-nano-coreml/model/'+key)
   assert sha(b)==pins[key]
   return b
  manifest=get('Manifest.json')
  spec=get('Data/com.apple.CoreML/model.mlmodel')
  raw=get('Data/com.apple.CoreML/weights/weight.bin')
 stock=Model_pb2.Model.FromString(spec)
 generate.check_layout(stock,raw)
 return stock,raw,manifest

def seeds(stock,raw,exports):
 original=(root/'lane-seeds.pb').read_bytes()
 assert sha(original)==(root/'seeds.sha256').read_text().strip()
 base=Model_pb2.Model.FromString(original)
 if not exports:return base
 # Optionally verify an independent trace and remap every weight by dtype, size and content.
 for k,expected in base.mlProgram.functions.items():
  here=exports/('lane'+k[5:] if k.startswith('lanes') else k)/'q8/TokenBlock.mlpackage/Data/com.apple.CoreML'
  part=Model_pb2.Model.FromString((here/'model.mlmodel').read_bytes())
  transplant(stock,part,raw,(here/'weights/weight.bin').read_bytes())
  f=part.mlProgram.functions['main']
  if f.opset!='CoreML8':
   assert f.opset=='CoreML7'
   b=copy.deepcopy(f.block_specializations[f.opset])
   del f.block_specializations[f.opset]
   f.opset='CoreML8'
   f.block_specializations[f.opset].CopyFrom(b)
  d=next(x for x in base.description.functions if x.name==k)
  assert list(d.input)==list(part.description.input) and list(d.output)==list(part.description.output)
  assert serial(f)==serial(expected),k
 return base
def build(side,stock,raw,manifest,bank,output):
 p=root.parent/'templates'/side
 meta=read(p/'assets.json')
 assert sha(raw)==meta['weights']
 requested=read(p/'functions.json')
 variants=read(p/'design.json')['variants']
 shapes=read(p/'planes.json')
 model=copy.deepcopy(stock)
 model.description.ClearField('functions')
 model.mlProgram.ClearField('functions')
 model.description.metadata.shortDescription='Whisper Notes. Independent and sequential decoding with one shared Nano weight file.'
 def add(key,d,f):
  assert key==d.name and key not in model.mlProgram.functions and f.opset=='CoreML8'
  assert sha(serial(f))==requested[key],key
  model.description.functions.add().CopyFrom(d)
  model.mlProgram.functions[key].CopyFrom(f)
 for key in 'fresh tiny compact short narrow word phase crossLarge crossMedium crossSmall'.split():
  create=persistent.modify if key.startswith('cross') else generate.modify
  d,f,_=create(stock,key,*variants[key])
  add(key,d,f)
 for k in 'join4 cross2 cross3 cross4 cross6 cross8 lanes2 lanes6 fast12 fast16 cross16'.split():
  if k not in requested:continue
  if k in ('join4','lanes2','lanes6'):
   d,f=take(bank,k,k)
  else:
   n,cross,context,cached=shapes[k]
   key='lanes'+str(n)
   d,f=take(bank,key,key)
   d.name=k
   resize(d,f,cross,context)
   if cached:cross_state(d,f)
  add(k,d,f)
 model.description.defaultFunctionName='fresh'
 assert set(requested)==set(model.mlProgram.functions.keys())
 allowed={i[0] for i in refs(stock,raw)}
 ids=[i[0] for i in refs(model,raw)]
 assert set(ids)<=allowed
 blob=serial(model)
 assert sha(blob)==meta['spec']
 target=p/'Frontier.mlpackage'
 assert (target/'Manifest.json').read_bytes()==manifest
 assert (target/'Data/com.apple.CoreML/model.mlmodel').read_bytes()==blob
 print(side,len(requested),'functions',len(ids),'references, verified',sha(blob))
 if output:
  out=output/side/'Frontier.mlpackage'
  dest=out/'Data/com.apple.CoreML'
  (dest/'weights').mkdir(mode=0o700,parents=True)
  (out/'Manifest.json').write_bytes(manifest)
  (dest/'model.mlmodel').write_bytes(blob)
  (dest/'weights/weight.bin').write_bytes(raw)

if __name__=='__main__':
 os.umask(0o077)
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('wn_zip',type=Path)
 p.add_argument('--exports',type=Path,help='Check freshly traced and quantized independent lane and join packages')
 p.add_argument('--output',type=Path,help='Write new mlpackages after each template passes')
 a=p.parse_args()
 assert not a.output or not a.output.exists()
 st,weights,manifest=load_wn(a.wn_zip)
 bank=seeds(st,weights,a.exports)
 for dev in ('A14','M5'):build(dev,st,weights,manifest,bank,a.output)
