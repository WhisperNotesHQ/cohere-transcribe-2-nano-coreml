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

"""Six-token causal prompt in one static prediction. Share weights with the
one-token decoder via a Core ML iOS 18 / macOS 15 multifunction package."""
from pathlib import Path
import tempfile,shutil,json
from decode_model import *
K=6

class Prompt(nn.Module):
    def __init__(self,step):
        super().__init__()
        self.layers=step.layers
        self.register_buffer("tokens",step.tokens)
        self.register_buffer("norm",step.norm)
        self.register_buffer("cs",step.rotary_mask[:K,:D].clone())
        # Each pair of query heads attends to the same KV head with the
        # same causal mask. Flatten the pair for a single batched matmul.
        self.register_buffer("future",torch.triu(torch.full((K,K),-10000.),1).repeat(2,1))
    def forward(self,prompt,cross_keys,cross_values,cross_bias):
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
        logits=F.linear(rms(h[K-1:K])*self.norm,self.tokens)
        return logits,torch.stack(kbuf),torch.stack(vbuf)

def combine(ct,base,prompt,dest):
    step=ROOT/base/"NanoDecoderStep.mlpackage"
    kv=ROOT/base/"NanoCrossKV.mlpackage"
    desc=ct.utils.MultiFunctionDescriptor()
    desc.add_function(str(step),"main","main")
    desc.add_function(str(prompt),"main","prefill")
    desc.default_function_name="main"
    path=dest/"NanoDecoderStep.mlpackage"
    ct.utils.save_multifunction(desc,str(path))
    result=ct.models.MLModel(str(path),skip_model_load=True)
    assert result.__proxy__ is None
    spec=result.get_spec()
    assert spec.description.defaultFunctionName=="main"
    report={"spec":spec.specificationVersion}
    for desc in spec.description.functions:
        report[desc.name]={p.name:list(p.type.multiArrayType.shape) for p in [*desc.input,*desc.output]}
    assert report["prefill"]["prompt"]==[6] and report["prefill"]["new_keys"]==[L,G,K,D]
    assert report["main"]["self_keys"]==[L,G,T-1,D]
    def size(model):return sum(p.stat().st_size for p in model.rglob("weight.bin"))
    report["step_weight_bytes"]=size(step)
    report["multifunction_weight_bytes"]=size(path)
    print(base,report,flush=True)
    shutil.copytree(kv,dest/kv.name)
    return report

def main():
    from export import emit,ct
    from quantize import quantize
    import gc
    result={}
    step=DecoderStep(read_weights()).eval()
    prefix=Prompt(step).eval()
    with tempfile.TemporaryDirectory(dir=ROOT) as d:
        tmp=Path(d)
        name="NanoPrompt"
        tmpfp=tmp/(name+".mlpackage")
        args=(torch.tensor([13764,7,4,5,221,21],dtype=torch.int32),*demo_inputs()[4:])
        result["prefix"]=emit(prefix,args,name,["prompt","cross_keys","cross_values","cross_bias"],
            ["logits","new_keys","new_values"],tmp)
        del step,prefix
        gc.collect()
        dest=ROOT/"flex"
        dest.mkdir()
        result["prefix_q8"]=quantize(tmpfp,tmp/"q8")
        gc.collect()
        result["q8"]=combine(ct,"q8",tmp/"q8"/tmpfp.name,dest)
        (ROOT/"multifunction.json").write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":main()
