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

"""Per-output-channel symmetric int8 weights. Preserve small tensors and all float operations."""
from decode_model import *
import coremltools as ct
import coremltools.optimize as cto
import numpy as np
import gc,time

def quantize(source,out):
    out.mkdir(exist_ok=True,parents=True)
    start=time.monotonic()
    original=ct.models.MLModel(str(source),skip_model_load=True)
    assert original.__proxy__ is None
    opt=cto.coreml
    cfg=opt.OptimizationConfig(global_config=opt.OpLinearQuantizerConfig(
        mode="linear_symmetric",dtype="int8",granularity="per_channel",weight_threshold=250_000))
    ml=opt.linear_quantize_weights(original,cfg)
    assert ml.__proxy__ is None
    path=out/source.name
    ml.save(str(path))
    src=original.get_spec()
    spec=ml.get_spec()
    assert src.description.input==spec.description.input and src.description.output==spec.description.output
    ops=[op for b in spec.mlProgram.functions["main"].block_specializations.values() for op in b.operations]
    converted={o.outputs[0].name:[int(d.constant.size) for d in o.outputs[0].type.tensorType.dimensions]
               for o in ops if "dequantize" in o.type}
    report={"seconds":round(time.monotonic()-start,3),
            "spec":spec.specificationVersion,"compressed":converted,
            "weight_bytes":sum(p.stat().st_size for p in path.rglob("weight.bin"))}
    print(json.dumps(report),flush=True)
    assert len(converted)>0 and all(len(s)==2 and s[1] in (1024,768,3072) for s in converted.values())
    return report

if __name__=="__main__":
    src=ROOT/"out"
    dest=ROOT/"q8"
    report={}
    for name in ["NanoCrossKV","NanoDecoderStep"]:
        report[name]=quantize(src/(name+".mlpackage"),dest)
        gc.collect()
    (dest/"quantize.json").write_text(json.dumps(report,indent=2)+"\n")
