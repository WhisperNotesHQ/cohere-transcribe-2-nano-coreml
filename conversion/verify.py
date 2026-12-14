# Copyright 2026 Whisper Notes
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Causal verification in one static prediction. Share weights with the
one-token decoder via a Core ML iOS 18 / macOS 15 multifunction package."""
from decode_model import *

class Verify(nn.Module):
    def __init__(self,step,width):
        super().__init__()
        self.width=K=width
        self.layers=step.layers
        self.register_buffer("tokens",step.tokens)
        self.register_buffer("norm",step.norm)
        self.register_buffer("cs",step.rotary_mask[:K,:D].clone())
        # Each pair of query heads attends to the same KV head with the
        # same causal mask. Flatten the pair for a single batched matmul.
        self.register_buffer("future",torch.triu(torch.full((K,K),-10000.),1).repeat(2,1))
    def forward(self,prompt,cross_keys,cross_values,cross_bias):
        K=self.width
        h=F.embedding(prompt,self.tokens)
        c,s=self.cs.split(D//2,dim=1)
        kbuf=[];vbuf=[]
        for i,b in enumerate(self.layers):
            q,k,v=F.linear(rms(h)*b.sn,b.qkv).split((N,G*D,G*D),dim=1)
            q=rotate(rms(q.reshape(K,H,D).transpose(0,1))*b.sqn,c,s)
            k=rotate(rms(k.reshape(K,G,D).transpose(0,1))*b.skn,c,s)
            v=v.reshape(K,G,D).transpose(0,1)
            kbuf.append(k);vbuf.append(v)
            scores=torch.bmm(q.reshape(G,2*K,D),k.transpose(1,2))
            a=torch.softmax(scores*(D**-0.5)+self.future,dim=-1)
            context=torch.bmm(a,v).reshape(H,K,D).transpose(0,1).reshape(K,N)
            h=h+F.linear(context,b.so)
            q=rms(F.linear(rms(h)*b.cn,b.cq).reshape(K,H,D).transpose(0,1))*b.cqn
            a=torch.softmax(torch.bmm(q,cross_keys[i])*(D**-0.5)+cross_bias,dim=-1)
            h=h+F.linear(torch.bmm(a,cross_values[i]).transpose(0,1).reshape(K,N),b.co)
            g,u=F.linear(rms(h)*b.fn,b.gate_up).chunk(2,dim=-1)
            h=h+F.linear(F.silu(g)*u,b.down)
        logits=F.linear(rms(h)*self.norm,self.tokens)
        return torch.argmax(logits,dim=1).to(torch.int32),torch.stack(kbuf),torch.stack(vbuf)
