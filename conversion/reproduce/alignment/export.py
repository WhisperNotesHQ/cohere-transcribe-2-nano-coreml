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

"""Standalone Core ML boundary head and original BF16 CTC parameters."""
import sys, json, collections
from heads import *
import numpy as np
import coremltools as ct

def shape(fn):
    return ct.EnumeratedShapes(shapes=[fn(n) for n in MELS], default=fn(MELS[0]))

def main():
    OUT.mkdir()
    CHECKS.mkdir()
    wsha="4b59b6cec716eb988ac7e2e519293d42c5ddd6c615f58914849508f6d2bedc14"
    if sys.byteorder!="little" or digest(SRC/'model.safetensors')!=wsha:
        raise ValueError("wrong source or byte order")
    rec = {'revision': SHA, 'model_sha256': wsha}
    src=weights()
    rows=ctc_rows(src)
    names=vocab()
    (OUT/'ctc_vocab.json').write_text(json.dumps(names, ensure_ascii=False, separators=(',',':')))
    packed=OUT/'NanoCTC.bf16'
    rows.view(torch.int16).numpy().astype('<i2',copy=False).tofile(packed)
    assert packed.stat().st_size == (BLANK+1)*(WIDTH+1)*2
    m = Boundary(src)
    example=synthetic(501,237)
    traced=torch.jit.trace(m,example,check_trace=False)
    model=ct.convert(
        traced,
        inputs=[
            ct.TensorType(name='boundary_hidden', shape=shape(lambda n:(1,(n+7)//8,768)), dtype=np.float16),
            ct.TensorType(name='features', shape=shape(lambda n:(1,n,128)), dtype=np.float32),
            ct.TensorType(name='feature_mask', shape=shape(lambda n:(1,n)), dtype=np.float32)
        ],
        outputs=[ct.TensorType(name='boundary_logits',dtype=np.float32)],
        convert_to='mlprogram',minimum_deployment_target=ct.target.iOS18,
        compute_precision=ct.precision.FLOAT32,compute_units=ct.ComputeUnit.CPU_ONLY,skip_model_load=True)
    spec=model.get_spec()
    rec['operations']=dict(collections.Counter(
        op.type for op in spec.mlProgram.functions['main'].block_specializations['CoreML8'].operations))
    rec['shapes']={x.name:[list(s.shape) for s in x.type.multiArrayType.enumeratedShapes.shapes] for x in spec.description.input}
    assert rec['shapes']=={'boundary_hidden':[[1,(n+7)//8,768] for n in MELS],
                           'features':[[1,n,128] for n in MELS],'feature_mask':[[1,n] for n in MELS]}
    model.short_description='Cohere Transcribe 2.0 Nano. FP32 masked 10ms word boundary head. CTC projected separately.'
    model.user_defined_metadata['source_revision']=SHA
    model.user_defined_metadata['checkpoint_sha256']=wsha
    model.save(str(OUT/'NanoBoundary.mlpackage'))
    rec['files']={str(p.relative_to(OUT)):{'bytes':p.stat().st_size,'sha256':digest(p)} for p in sorted(OUT.rglob('*'))
                  if p.is_file() and (p.name in ('ctc_vocab.json','NanoCTC.bf16') or '.mlpackage/' in str(p))}
    (CHECKS/'export.json').write_text(json.dumps(rec,indent=2)+'\n')
    print('Export completed',rec['shapes'],rec['operations'])

if __name__=='__main__':
    main()
