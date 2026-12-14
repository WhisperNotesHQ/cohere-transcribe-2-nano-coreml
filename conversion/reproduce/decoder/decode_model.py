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

"""Decoder experiment for our Core ML conversion of Cohere Transcribe 2 Nano. CohereLabs weights, Apache-2.0.
Independent implementation following the official cohere_asr_v2 equations.
This is a batch-one, one-token static graph. No MLModel load or remote code.
"""
import os
for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name]="2"

import hashlib, json
from pathlib import Path
import torch
import torch.nn as nn
import torch.nn.functional as F
from safetensors import safe_open

torch.set_num_threads(2)
torch.set_num_interop_threads(1)
torch.set_grad_enabled(False)
ROOT=Path(__file__).resolve().parent
SOURCE=ROOT.parent/"source"
CKPT=SOURCE/"model.safetensors"
REV="bb5db01cc62986c11ea68c7e141ca95a262cc35b"
SHA="4b59b6cec716eb988ac7e2e519293d42c5ddd6c615f58914849508f6d2bedc14"
L,H,G,D,T,E,V = 4,8,4,128,352,438,16384
N=H*D
EPS=2.44140625e-10
PREFIX="transf_decoder._decoder."

def read_weights():
    with CKPT.open("rb") as f:
        if CKPT.stat().st_size != 912147414 or hashlib.file_digest(f, "sha256").hexdigest() != SHA:
            raise ValueError("checkpoint mismatch")
    config=json.loads((SOURCE/"config.json").read_text())
    assert config["tie_word_embeddings"]
    cfg=config["decoder_config"]
    assert [cfg[k] for k in ("hidden_size","vocab_size","num_hidden_layers","num_attention_heads","num_key_value_heads","head_dim","rms_norm_eps","encoder_hidden_size")]==[N,V,L,H,G,D,EPS,768]
    with safe_open(CKPT,framework="pt",device="cpu") as reader:
        # Keep BF16 mmaps until each projection is materialized.
        return {k[len(PREFIX):-7]:reader.get_tensor(k) for k in reader.keys()
                if k.startswith(PREFIX) and k.endswith(".weight")}

def rms(x):
    # The official eps is smaller than FP16 can represent. Rescale by the
    # largest component per row, with a floor 2^-9. Exact identity in real
    # arithmetic. For an all-zero row, eps*512^2 = 6.4e-5 is a *normal* half.
    # Multiply for squares, avoiding half-power kernels on older hardware.
    amplitude=torch.clamp_min(x.abs().amax(dim=-1,keepdim=True),1/512)
    u=x/amplitude
    v=(1/512)/amplitude
    return u*torch.rsqrt((u*u).mean(dim=-1,keepdim=True)+(v*v)*(EPS*512*512))

def weight(module, name, tensor):
    module.register_buffer(name,tensor.float().contiguous())

class CrossKV(nn.Module):
    def __init__(self,w):
        super().__init__()
        weight(self,"bridge",w["encoder_bridge"])
        def take(key):return [w[f"layers.{i}.cross_attention.{key}"] for i in range(L)]
        weight(self,"key",torch.cat(take("k_proj")))
        weight(self,"value",torch.cat(take("v_proj")))
        weight(self,"kn",torch.stack(take("k_norm")).reshape(1,L,1,D))

    def forward(self,encoder_hidden):
        enc=F.linear(encoder_hidden,self.bridge)
        k=F.linear(enc,self.key).reshape(E,L,H,D)
        v=F.linear(enc,self.value).reshape(E,L,H,D)
        return (rms(k)*self.kn).permute(1,2,3,0),v.permute(1,2,0,3)

def rotate(x,c,s):
    a,b=x.split(D//2,dim=-1)
    return torch.cat((a*c-b*s,b*c+a*s),dim=-1)

class Layer(nn.Module):
    def __init__(self,w,i):
        super().__init__()
        def get(k):return w[f"layers.{i}.{k}"]
        for key,original in [("sn","self_norm"),("cn","cross_norm"),("fn","ffn_norm"),
                             ("sqn","self_attention.q_norm"),("skn","self_attention.k_norm"),
                             ("cqn","cross_attention.q_norm"),("so","self_attention.o_proj"),
                             ("cq","cross_attention.q_proj"),("co","cross_attention.o_proj"),
                             ("down","ffn.down_proj")]:
            weight(self,key,get(original))
        weight(self,"qkv",torch.cat([get("self_attention."+k+"_proj") for k in "qkv"]))
        weight(self,"gate_up",torch.cat([get("ffn."+k+"_proj") for k in ["gate","up"]]))

    def forward(self,h,pk,pv,ck,cv,c,s,mask,cross_bias):
        q,k,v=F.linear(rms(h)*self.sn,self.qkv).split((N,G*D,G*D),dim=-1)
        q=rotate(rms(q.reshape(G,2,D))*self.sqn,c,s)
        k=rotate(rms(k.reshape(G,1,D))*self.skn,c,s)
        v=v.reshape(G,1,D)

        # Two query heads per KV head, without materializing the repeated cache.
        # The final softmax column is always this step's key. No scatter into
        # past K/V and no [T,D] concatenation or full cache output on each step.
        prev=torch.bmm(q,pk.transpose(1,2))
        current=(q*k).sum(dim=-1,keepdim=True)
        attn=torch.softmax(torch.cat((prev,current),dim=-1)*(D**-0.5)+mask,dim=-1)
        past_prob,now_prob=attn.split((T-1,1),dim=-1)
        value=torch.bmm(past_prob,pv)+now_prob*v
        h=h+F.linear(value.reshape(1,N),self.so)

        q=rms(F.linear(rms(h)*self.cn,self.cq).reshape(H,1,D))*self.cqn
        a=torch.softmax(torch.bmm(q,ck)*(D**-0.5)+cross_bias,dim=-1)
        h=h+F.linear(torch.bmm(a,cv).reshape(1,N),self.co)
        gate,up=F.linear(rms(h)*self.fn,self.gate_up).chunk(2,dim=-1)
        h=h+F.linear(F.silu(gate)*up,self.down)
        return h,k,v

class DecoderStep(nn.Module):
    def __init__(self,w):
        super().__init__()
        self.layers=nn.ModuleList([Layer(w,i) for i in range(L)])
        weight(self,"tokens",w["embedding.token_embedding"])
        weight(self,"norm",w["final_norm"])
        # Static 352-position table. Last mask column = current, every time.
        pos=torch.arange(T,dtype=torch.float32)[:,None]
        phase=pos / (10000**(torch.arange(0,D,2,dtype=torch.float32)/D))
        mask=torch.zeros(T,T)
        mask[:,:-1]=(torch.arange(T-1)[None,:]>=pos)*(-10000.)
        weight(self,"rotary_mask",torch.cat([phase.cos(),phase.sin(),mask],dim=-1))

    def forward(self,token,position,self_keys,self_values,cross_keys,cross_values,cross_bias):
        h=F.embedding(token,self.tokens)
        c,s,mask=F.embedding(position,self.rotary_mask).split((D//2,D//2,T),dim=-1)
        keys,values=[],[]
        for i,layer in enumerate(self.layers):
            h,k,v=layer(h,self_keys[i],self_values[i],cross_keys[i],cross_values[i],c,s,mask,cross_bias)
            keys.append(k)
            values.append(v)
        logits=F.linear(rms(h)*self.norm,self.tokens)
        return logits,torch.stack(keys,dim=0),torch.stack(values,dim=0)

def demo_inputs():
    tok=torch.tensor([13764],dtype=torch.int32)
    return (tok,torch.zeros(1,dtype=torch.int32),torch.zeros(L,G,T-1,D),
            torch.zeros(L,G,T-1,D),torch.zeros(L,H,D,E),torch.zeros(L,H,E,D),torch.zeros(1,E))
