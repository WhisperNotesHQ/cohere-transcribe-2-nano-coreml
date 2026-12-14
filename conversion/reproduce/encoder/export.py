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

"""Static ML Program exporter. Never loads a model for prediction."""
from weights import HERE, Weights, H, digest, require, np
from graph import build
from types import SimpleNamespace
from collections import Counter
import gc
import json
import time
import torch
torch.set_num_threads(2)
torch.set_num_interop_threads(2)
import coremltools as ct
from coremltools.converters.mil import Builder as mb
from coremltools.converters.mil.mil import types
from coremltools.proto import FeatureTypes_pb2

def piece(reader, opt, first, last, out):
    t0 = time.monotonic()
    mel = 100*opt.seconds + 1
    t = (mel+7)//8
    pieces = opt.pieces
    name = 'CohereEncoder' + (str(first//6 + 1) if pieces == 4 else '')
    print('Building', name, mel, t, first, last, flush=True)
    def create(data,mask):
        result = build(mb, reader, mel, first,last, data,mask, norm=opt.norm, attention=opt.attention)
        return list(result.values())
    target = ct.target.iOS18
    if first == 0:
        @mb.program(input_specs=[mb.TensorSpec(shape=(1,mel,128),dtype=types.fp32),
                                 mb.TensorSpec(shape=(1,mel),dtype=types.fp32)],opset_version=target)
        def program(features,feature_mask):
            return create(features,feature_mask)
    else:
        @mb.program(input_specs=[mb.TensorSpec(shape=(1,t,H),dtype=types.fp16),
                                 mb.TensorSpec(shape=(1,t),dtype=types.fp32)],opset_version=target)
        def program(hidden_in,frame_mask):
            return create(hidden_in,frame_mask)
    print('Graph ready in',round(time.monotonic()-t0,2),'s', flush=True)
    # Builder supplied explicit dtypes. No default fp16 rewrite (it could truncate epsilon).
    ml = ct.convert(program, source='milinternal', convert_to='mlprogram',
                    minimum_deployment_target=target, compute_precision=ct.precision.FLOAT32,
                    pass_pipeline=ct.PassPipeline.EMPTY, skip_model_load=True)
    ml.author = 'Whisper Notes research'
    ml.license = 'Apache-2.0'
    ml.user_defined_metadata.update({k:str(v) for k,v in reader.meta.items()})
    ml.user_defined_metadata.update({'normalization':opt.norm,'attention':opt.attention,
                                     'layers':f'[{first},{last})','mel_frames':str(mel)})
    spec = ml.get_spec()
    opcodes = [op.type for block in spec.mlProgram.functions['main'].block_specializations.values()
               for op in block.operations]
    ops = Counter(opcodes)
    for illegal in ('pow','floor_div','floor','reduce_sum','range_1d','shape'):
        require(not ops[illegal], 'unexpected op '+illegal)
    require(ops['rsqrt'] == 5*(last-first) + int(last == 24), 'missing normalizations')
    require(ops['slice_by_index'] == (3 if first==0 else 0), 'missing masks')
    def io(desc):
        return {f.name:dict(shape=list(f.type.multiArrayType.shape),
                           dtype=FeatureTypes_pb2.ArrayFeatureType.ArrayDataType.Name(f.type.multiArrayType.dataType))
                for f in desc}
    inputs, outputs = io(spec.description.input),io(spec.description.output)
    labels = {'encoder_hidden' if last==24 else 'hidden_out'}
    if first<=8<last:
        labels.add('timestamp_hidden')
    if first<=18<last:
        labels.add('boundary_hidden')
    require(set(outputs) == labels, 'bad outputs '+str(outputs))
    require(all(v == dict(shape=[1,t,H],dtype='FLOAT16') for v in outputs.values()),'bad layout '+str(outputs))
    path = out / (name+'.mlpackage')
    ml.save(str(path))
    report = dict(package=path.name,layers=[first,last],inputs=inputs,outputs=outputs,ops=dict(sorted(ops.items())),
                  files={str(f.relative_to(path)):dict(size=f.stat().st_size,sha256=digest(f))
                         for f in sorted(path.rglob('*')) if f.is_file()},
                  seconds=round(time.monotonic()-t0,3))
    print(json.dumps(report),flush=True)
    return report

def main():
    opt = SimpleNamespace(out='out', seconds=35, pieces=1, norm='scaled', attention='manual')
    out = (HERE / opt.out).resolve()
    require(HERE in out.parents, 'out must be under encoder')
    out.mkdir(parents=True,exist_ok=False)
    reader = Weights()
    meta = dict(**reader.meta, settings=vars(opt), coremltools=ct.__version__,numpy=np.__version__,
                scripts={s:digest(HERE/s) for s in ('weights.py','graph.py','export.py')},pieces=[])
    n = 24//opt.pieces
    for i in range(0,24,n):
        meta['pieces'].append(piece(reader, opt,i,i+n,out))
        gc.collect()
    reader.finish()
    (out/'export.json').write_text(json.dumps(meta,indent=2)+'\n')
    print('Verified all', len(reader.used), 'encoder tensors.',flush=True)

if __name__ == '__main__':
    main()
