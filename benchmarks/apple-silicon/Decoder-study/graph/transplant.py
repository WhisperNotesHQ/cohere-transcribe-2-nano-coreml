"""Check whether a newly traced block uses *only* the pinned decoder's weights.

The output is a Core ML source package with multiple functions. All references are
to bytes in the original WN model. If this cannot be shown, stop before writing.
"""
from pathlib import Path
import sys,hashlib,collections,subprocess,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pin import *
from generate import one,check_layout,modify,settings,replace_seq
def refs(spec,payload):
 for name in sorted(spec.mlProgram.functions):
  f=spec.mlProgram.functions[name]
  for block in f.block_specializations.values():
   for op in block.operations:
    for k,v in op.attributes.items():
     if v.WhichOneof('value')!='blobFileValue':continue
     ref=v.blobFileValue
     assert ref.fileName=='@model_path/weights/weight.bin'
     tag,dtype,n,base=struct.unpack_from('<IIQQ',payload,ref.offset)
     assert tag==0xdeadbeef and base+n<=len(payload)
     data=payload[base:base+n]
     yield (dtype,n,hashlib.sha256(data).hexdigest()),op.outputs[0].name+'.'+k,ref,v
def transplant(base,spec,old,new):
 index={}
 for id,op,r,v in refs(base,old):index[id]=r.offset
 count=0;invalid=[]
 for id,op,r,v in refs(spec,new):
  if id not in index:
   invalid.append((op,id[:2],r.offset))
   continue
  r.offset=index[id]
  count+=1
 print('Verified exact data and type of',count,'blobs. Unmatched:',len(invalid), invalid[:4])
 if invalid:raise ValueError('Unexpected projection weights. No model produced.')
