"""Specialize our own pinned decoder. No peer model or training data required."""
import sys,os,hashlib,json,subprocess,copy,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pin import Model_pb2
assert __debug__
def one(u):
 u=list(u);assert len(u)==1
 return u[0]
def dims(typ):
 return [v.constant.size for v in typ.tensorType.dimensions]
def fix_dims(x,replacements):
 for q in x.tensorType.dimensions:
  if q.constant.size in replacements:q.constant.size=replacements[q.constant.size]
def field(op,key):
 return one(op.inputs[key].arguments).name
def replace_seq(v,s):
 del v[:];v.extend(s)
def prune(b):
 used=set(b.outputs)
 keep=[]
 for op in reversed(b.operations):
  if used.intersection(t.name for t in op.outputs):
   keep.append(op)
   for v in op.inputs.values():
    for arg in v.arguments:
     if arg.name:used.add(arg.name)
 replace_seq(b.operations,reversed(keep))
def modify(model,key,word,rotate,half,cross,context):
 assert not (not rotate and context!=352)
 d=copy.deepcopy(one(u for u in model.description.functions if u.name=='main'))
 f=copy.deepcopy(model.mlProgram.functions['main'])
 b=one(f.block_specializations.values())
 d.name=key
 edits={}
 def rename(old,new):
  assert old not in edits
  edits[old]=new
 def rebind(name,new,op):
  original=one(v for v in f.inputs if v.name==name)
  out=one(op.outputs)
  original.name=new;original.type.CopyFrom(out.type)
  spec=one(x for x in d.input if x.name==name)
  spec.name=new;spec.shortDescription=new
  spec.type.multiArrayType.dataType=65552
  replace_seq(spec.type.multiArrayType.shape,dims(out.type))
  rename(out.name,new)
 assert sum(op.type=='gather' for op in b.operations)==2
 for op in b.operations:
  if op.type=='gather':
   x=field(op,'x')
   if word and x=='tokens_to_fp16_quantized':rebind('token','embedding',op)
   if rotate and x=='rotary_mask_to_fp16':rebind('position','phase_mask',op)
 if half:
  cast=one(t for t in b.operations if any(v.name=='logits'for v in t.outputs))
  assert cast.type=='cast'
  source=field(cast,'x')
  cast.outputs[0].name='unused_logits'
  head=one(t for t in b.operations if any(v.name==source for v in t.outputs))
  assert head.type=='linear'and dims(head.outputs[0].type)==[1,16384]
  head.outputs[0].name='logits'
  one(v for v in d.output if v.name=='logits').type.multiArrayType.dataType=65552
 for op in b.operations:
  for v in op.inputs.values():
   for arg in v.arguments:
    if arg.name in edits:arg.name=edits[arg.name]
 prune(b)
 replace={438:cross,351:context-1,352:context,480:128+context}
 if cross!=438 or context!=352:
  for v in f.inputs:fix_dims(v.type,replace)
  for v in d.input:
   sh=v.type.multiArrayType.shape
   replace_seq(sh,[replace.get(v,v) for v in sh])
  for op in b.operations:
   for v in op.outputs:fix_dims(v.type,replace)
   if op.type=='const':
    att=op.attributes['val']
    if att.WhichOneof('value')=='immediateValue':
     t=att.immediateValue.tensor
     if t.WhichOneof('value')=='ints':
      values=t.ints.values
      replace_seq(values,[replace.get(v,v) for v in values])
 names={it.name for it in f.inputs}
 for op in b.operations:
  for v in op.inputs.values():
   for arg in v.arguments:
    assert not arg.name or arg.name in names,(key,arg.name)
  names.update(v.name for v in op.outputs)
 assert set(b.outputs)<=names
 assert [(t.name,dims(t.type))for t in f.inputs]==[(t.name,list(t.type.multiArrayType.shape))for t in d.input]
 assert sum(op.type=='gather' for op in b.operations)==2-int(word)-int(rotate)
 return d,f,len(b.operations)
def check_layout(s,w):
 b=one(s.mlProgram.functions['main'].block_specializations.values())
 files={}
 for op in b.operations:
  if op.outputs[0].name in ('tokens_to_fp16_quantized','rotary_mask_to_fp16'):
   for key,x in op.attributes.items():
    if x.WhichOneof('value')!='blobFileValue':continue
    off=x.blobFileValue.offset
    tag,dt,n,absolute=struct.unpack_from('<IIQQ',w,off)
    assert tag==0xdeadbeef and absolute==off+64 and absolute+n<=len(w)
    files[key]=(absolute,n)
 assert files=={'quantized_data':(128,16777216),'zero_point':(16777408,16384),'scale':(16793856,32768),'val':(16826688,337920)},files
 assert not any(w[16777408:16777408+16384])
 return files
settings={
 'word':(1,0,0,438,352),'phase':(0,1,0,438,352),'fresh':(1,1,0,438,352),'half':(1,1,1,438,352),
 'narrow':(1,1,0,192,352),'short':(1,1,0,64,352),'compact':(1,1,0,192,128),
 'tiny':(1,1,0,64,64),'trim':(1,1,0,438,224),'rounded':(1,1,0,448,352),'cut':(1,1,0,438,128),
 'main':(0,0,0,438,352)}
