"""Independent greedy decoder lanes. Parameters and original projection shapes unchanged.
Intended for separate windows in long files, never as a short-clip latency claim.
"""
import sys,gc,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from block import src,emit,quantize,nn,torch,F,rms,rotate,DecoderStep,N,H,G,D,E,T,L
class Lanes(nn.Module):
 def __init__(self,step,n):
  super().__init__()
  self.blocks=step.layers
  self.register_buffer('norm',step.norm)
  self.register_buffer('tokens',step.tokens)
  self.n=n
 def forward(self,embedding,phase,validity,self_keys,self_values,cross_keys,cross_values,cross_bias):
  n=self.n;g=n*G;m=n*H
  c,s=phase.split(D//2,dim=-1)
  h=embedding
  keys=[];vals=[]
  for i,b in enumerate(self.blocks):
   q,k,v=F.linear(rms(h)*b.sn,b.qkv).split((N,G*D,G*D),dim=-1)
   q=rotate(rms(q.reshape(g,2,D))*b.sqn,c,s)
   k=rotate(rms(k.reshape(g,1,D))*b.skn,c,s)
   v=v.reshape(g,1,D)
   keys.append(k);vals.append(v)
   prev=torch.bmm(q,self_keys[i].transpose(1,2))
   current=(q*k).sum(dim=-1,keepdim=True)
   prob=torch.softmax(torch.cat((prev,current),dim=-1)*(D**-0.5)+validity,dim=-1)
   old,new=prob.split((T-1,1),dim=-1)
   ctx=torch.bmm(old,self_values[i])+new*v
   h=h+F.linear(ctx.reshape(n,N),b.so)
   q=rms(F.linear(rms(h)*b.cn,b.cq).reshape(m,1,D))*b.cqn
   attn=torch.softmax(torch.bmm(q,cross_keys[i])*(D**-.5)+cross_bias,dim=-1)
   h=h+F.linear(torch.bmm(attn,cross_values[i]).reshape(n,N),b.co)
   gate,up=F.linear(rms(h)*b.fn,b.gate_up).chunk(2,dim=-1)
   h=h+F.linear(F.silu(gate)*up,b.down)
  return F.linear(rms(h)*self.norm,self.tokens),torch.stack(keys),torch.stack(vals)
def emit_lanes(out,n):
 assert n in (2,3,4,6,8,12,16)
 step=DecoderStep(src.read_weights())
 obj=Lanes(step,n)
 inputs=[(n,N),(n*G,1,D),(n*G,1,T),(L,n*G,T-1,D),(L,n*G,T-1,D),(L,n*H,D,E),(L,n*H,E,D),(n*H,1,E)]
 values=tuple(torch.zeros(*v)for v in inputs)
 names=['embedding','phase','validity','self_keys','self_values','cross_keys','cross_values','cross_bias']
 # Catch accidental cross-lane attention and cache permutations before export.
 torch.manual_seed(30858)
 noise=tuple(torch.randn(v.shape)*.1 for v in values)
 ids=torch.randint(0,16384,(n,),dtype=torch.int32)
 positions=torch.arange(6,n+6,dtype=torch.int32)
 data=(step.tokens[ids],step.rotary_mask[positions,:128].repeat_interleave(G,dim=0).unsqueeze(1),
       step.rotary_mask[positions,128:].repeat_interleave(G,dim=0).unsqueeze(1),*noise[3:7],noise[7][::H].repeat_interleave(H,dim=0))
 output=obj(*data)
 assert all(x.isfinite().all() for x in output)
 for i in range(n):
  slices=[x[:,i*j:(i+1)*j]for x,j in zip(data[3:7],[G,G,H,H])]
  expected=step(ids[i:i+1],positions[i:i+1],*slices,data[7][i*H])
  actual=(output[0][i:i+1],output[1][:,i*G:(i+1)*G],output[2][:,i*G:(i+1)*G])
  for x,y in zip(expected,actual):
   torch.testing.assert_close(x,y,rtol=.001,atol=.001)
 print('independent lane check passed',n,flush=True)
 out.mkdir(exist_ok=False)
 emit(obj,values,'TokenBlock',names,['logits','new_keys','new_values'],out)
 del obj,step,values,noise,data,output
 gc.collect()
 quantize(out/'TokenBlock.mlpackage',out/'q8')
if __name__=='__main__':
 src.SOURCE=Path(sys.argv[2]).resolve()
 src.CKPT=src.SOURCE/'model.safetensors'
 emit_lanes(Path(sys.argv[3]),int(sys.argv[4]))
