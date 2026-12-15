"""Whisper Notes 2026. Isolate cache traffic without retraining or new weights.
Turn fixed cross projections and optional per-request self caches into MLState.
The caller starts each utterance with its own prefill in a fresh state. Each
cached row is initially zero and written exactly once. The last step is never
read again. Masked summation saves a dynamic scatter in the full-state option.
"""
import sys,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import generate as gen
from generate import replace_seq,one,dims
original=gen.modify
def modify(model,key,word,rotate,half,cross,context):
 d,f,n=original(model,key,word,rotate,half,cross,context)
 if key in ('fresh','compact','main','narrow','cut'):return d,f,n
 b=one(f.block_specializations.values())
 full=key.startswith('all')
 names=['cross_keys','cross_values']
 if full:names+=['self_keys','self_values']
 template=one([next(x for x in b.operations if x.type=='mul')])
 ty=type(template)
 def operator(kind,parameters,name,out=None):
  new=ty(type=kind)
  param=new.attributes['name']
  param.CopyFrom(template.attributes['name'])
  param.immediateValue.tensor.strings.values[0]=name
  for k,v in parameters.items():
   new.inputs[k].arguments.add().name=v
  if out is not None:
   r=new.outputs.add()
   r.name=name
   r.type.CopyFrom(out)
  return new
 front=[];end=[]
 types={}
 for name in names:
  value=one(x for x in f.inputs if x.name==name)
  desc=one(x for x in d.input if x.name==name)
  spec=d.state.add()
  spec.name=name+'_state'
  spec.type.stateType.arrayType.CopyFrom(desc.type.multiArrayType)
  types[name]=copy.deepcopy(value.type)
  value.name=spec.name
  value.type.stateType.wrappedType.CopyFrom(types[name])
  front.append(operator('read_state',{'input':spec.name},name,types[name]))
 replace_seq(d.input,[x for x in d.input if x.name not in names])
 if full:
  mask=f.inputs.add()
  mask.name='slot'
  tensor=mask.type.tensorType
  tensor.dataType=types['self_keys'].tensorType.dataType
  tensor.rank=4
  shape=[1,1,context-1,1]
  for v in shape:tensor.dimensions.add().constant.size=v
  spec=d.input.add()
  spec.name='slot'
  spec.type.multiArrayType.shape.extend(shape)
  spec.type.multiArrayType.dataType=65552
  for name in ['keys','values']:
   src='self_'+name
   shape=types[src]
   end.extend([operator('mul',{'x':'new_'+name,'y':'slot'},name+'_at_slot',shape),
               operator('add',{'x':src,'y':name+'_at_slot'},name+'_next',shape),
               operator('write_state',{'input':src+'_state','data':name+'_next'},name+'_store')])
  replace_seq(d.output,[x for x in d.output if x.name=='logits'])
  replace_seq(b.outputs,['logits'])
 replace_seq(b.operations,front+list(b.operations)+end)
 assert all(x.type.WhichOneof('type')=='stateType' for x in f.inputs if x.name.endswith('_state'))
 return d,f,len(b.operations)
