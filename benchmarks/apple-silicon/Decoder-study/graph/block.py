"""Whisper Notes, Apache-2.0. Fixed width causal verification with an explicit prefix cache.
No prior prefix or accepted result is shared across recordings. Read published conversion modules locally.
"""
import os,sys,time,hashlib
from pathlib import Path
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root))
import decode_model as src
from decode_model import nn,torch,F,rms,rotate,DecoderStep,N,H,G,D,E,T,L
from export import emit
from quantize import quantize
import gc
class Block(nn.Module):
 def __init__(self,step,k,store,past,mode):
  super().__init__()
  self.blocks=step.layers
  self.register_buffer('norm',step.norm)
  self.register_buffer('tokens',step.tokens)
  self.k=k
  self.storage=store
  self.past=past
  self.mode=mode
 def forward(self,embedding,phase,validity,self_keys,self_values,cross_keys,cross_values,cross_bias):
  k=self.k
  c,s=phase.split(D//2,dim=-1)
  h=embedding
  keys=[];values=[]
  for idx,b in enumerate(self.blocks):
   q,sk,sv=F.linear(rms(h)*b.sn,b.qkv).split((N,G*D,G*D),dim=-1)
   q=rotate(rms(q.reshape(k,H,D).transpose(0,1))*b.sqn,c,s).reshape(G,2*k,D)
   sk=rotate(rms(sk.reshape(k,G,D).transpose(0,1))*b.skn,c,s)
   sv=sv.reshape(k,G,D).transpose(0,1)
   keys.append(sk);values.append(sv)
   if self.mode=='split':
    ak=torch.bmm(q,self_keys[idx].transpose(1,2))
    bk=torch.bmm(q,sk.transpose(1,2))
    ah,bh=torch.softmax(torch.cat((ak,bk),dim=-1)*(D**-.5)+validity,dim=-1).split((self.past,k),dim=-1)
    y=torch.bmm(ah,self_values[idx])+torch.bmm(bh,sv)
   else:
    kk=torch.cat((self_keys[idx],sk),dim=1)
    vv=torch.cat((self_values[idx],sv),dim=1)
    weights=torch.softmax(torch.bmm(q,kk.transpose(1,2))*(D**-.5)+validity,dim=-1)
    y=torch.bmm(weights,vv)
   h=h+F.linear(y.reshape(H,k,D).transpose(0,1).reshape(k,N),b.so)
   q=rms(F.linear(rms(h)*b.cn,b.cq).reshape(k,H,D).transpose(0,1))*b.cqn
   attn=torch.softmax(torch.bmm(q,cross_keys[idx])*(D**-.5)+cross_bias,dim=-1)
   h=h+F.linear(torch.bmm(attn,cross_values[idx]).transpose(0,1).reshape(k,N),b.co)
   gate,up=F.linear(rms(h)*b.fn,b.gate_up).chunk(2,dim=-1)
   h=h+F.linear(F.silu(gate)*up,b.down)
  logits=F.linear(rms(h)*self.norm,self.tokens)
  return logits,torch.stack(keys),torch.stack(values)
def trial(out,k,storage,past,mode):
 name='TokenBlock'
 assert 1<=k<=32 and past>=k+6 and storage>=64 and mode in ('split','join')
 inputs=[(k,N),(k,D),(1,2*k,past+k),(L,G,past,D),(L,G,past,D),(L,H,D,storage),(L,H,storage,D),(1,storage)]
 values=tuple(torch.zeros(*a)for a in inputs)
 w=src.read_weights()
 step=DecoderStep(w)
 block=Block(step,k,storage,past,mode)
 sem=block(*values)
 assert all(x.isfinite().all()for x in sem)
 del w
 gc.collect()
 out.mkdir(exist_ok=False)
 emit(block,values,name,['embedding','phase','validity','self_keys','self_values','cross_keys','cross_values','cross_bias'],['logits','new_keys','new_values'],out)
 del block,step,sem
 gc.collect()
 quantize(out/(name+'.mlpackage'),out/'q8')
if __name__=='__main__':
 src.SOURCE=Path(sys.argv[2]).resolve()
 src.CKPT=src.SOURCE/'model.safetensors'
 trial(Path(sys.argv[3]),int(sys.argv[4]),int(sys.argv[5]),int(sys.argv[6]),sys.argv[7])
