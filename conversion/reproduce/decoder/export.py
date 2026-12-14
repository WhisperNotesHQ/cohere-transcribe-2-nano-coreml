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

from decode_model import *
import gc,time
import numpy as np
import coremltools as ct

def emit(module,example,name,inputs,outputs,outdir):
    start=time.monotonic()
    print("tracing",name,flush=True)
    traced=torch.jit.trace(module.eval(),example,strict=False,check_trace=False)
    ml=ct.convert(traced,convert_to="mlprogram",skip_model_load=True,
        minimum_deployment_target=ct.target.iOS17,
        inputs=[ct.TensorType(name=key,shape=tuple(value.shape),
                dtype=np.int32 if value.dtype==torch.int32 else np.float16)
                for key,value in zip(inputs,example)],
        outputs=[ct.TensorType(name=k,dtype=np.float32 if k=="logits" else np.float16)
                 for k in outputs],compute_precision=ct.precision.FLOAT16)
    ml.author="Whisper Notes research"
    ml.license="Apache-2.0"
    ml.user_defined_metadata["upstream_revision"]=REV
    ml.user_defined_metadata["checkpoint_sha256"]=SHA
    path=outdir/(name+".mlpackage")
    ml.save(str(path))
    desc=ml.get_spec().description
    ops=ml.get_spec().mlProgram.functions["main"].block_specializations
    opNames=[op.type for block in ops.values() for op in block.operations]
    report={"seconds":round(time.monotonic()-start,3),"ops":{x:opNames.count(x) for x in sorted(set(opNames))},
        "inputs":{i.name:list(i.type.multiArrayType.shape) for i in desc.input},
        "outputs":{o.name:list(o.type.multiArrayType.shape) for o in desc.output},
        "weight_bytes":sum(p.stat().st_size for p in path.rglob("weight.bin"))}
    if report["ops"].get("pow"): raise RuntimeError("Unexpected half power")
    print(json.dumps(report),flush=True)
    return report

def main():
    out=ROOT/"out"
    out.mkdir()
    w=read_weights()
    emit(CrossKV(w),(torch.zeros(1,E,768),),"NanoCrossKV",
         ["encoder_hidden"],["cross_keys","cross_values"],out)
    gc.collect()
    emit(DecoderStep(w),demo_inputs(),"NanoDecoderStep",
         ["token","position","self_keys","self_values","cross_keys","cross_values","cross_bias"],
         ["logits","new_keys","new_values"],out)

if __name__=="__main__":main()
