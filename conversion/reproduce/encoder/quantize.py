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

"""Post-training weight-only symmetric int8. The base is generated in this run."""
from weights import HERE, SHA, REV, digest, require, np
import time, json
from collections import Counter
import torch
torch.set_num_threads(2)
torch.set_num_interop_threads(2)
import coremltools as ct
from coremltools.optimize.coreml import OptimizationConfig, OpLinearQuantizerConfig, linear_quantize_weights

KIND = ('ff1.gate_up','ff1.down','qkv','attention.out','conv.in','conv.depth','conv.out','ff2.gate_up','ff2.down')


def ops(spec):
    return [op for b in spec.mlProgram.functions['main'].block_specializations.values() for op in b.operations]


def policy(i):
    if i < 6:
        return False,'subsampler.'+str(i)
    block, idx = divmod(i-6,9)
    kind = KIND[idx]
    # Keep the front, entry/exit blocks, all channel kernels, and the low-variance
    # QK projections in late blocks in half. Only wide 1x1 kernel matrices are eligible.
    keep = block in (0,23) or kind=='conv.depth' or (block >= 19 and kind=='qkv')
    return not keep,f'layers.{block}.{kind}'


def weight(op):
    return op.inputs['weight'].arguments[0].name


def run():
    base, out = HERE/'out', HERE/'q8'
    meta = json.loads((base/'export.json').read_text())
    require(meta['checkpoint']==SHA and meta['revision']==REV and len(meta['pieces'])==1,'base provenance')
    piece = meta['pieces'][0]
    name = 'CohereEncoder.mlpackage'
    require(piece['package']==name,'wrong source file')
    for file, record in piece['files'].items():
        require(digest(base/name/file)==record['sha256'],file+' mismatch')
    out.mkdir(parents=True,exist_ok=False)
    t0 = time.monotonic()
    model = ct.models.MLModel(str(base/name),skip_model_load=True)
    spec = model.get_spec()
    source_ops = ops(spec)
    conv = [op for op in source_ops if op.type == 'conv']
    require(len(conv)==222,'encoder layout')
    source_weights = {op.outputs[0].name:op for op in source_ops if op.type=='const'}
    config = OptimizationConfig()
    linear = OpLinearQuantizerConfig(mode='linear_symmetric',dtype=np.int8,
                                     granularity='per_channel',weight_threshold=32768)
    blocks = []
    params = 0
    for i,op in enumerate(conv):
        q,label = policy(i)
        key = weight(op)
        wt = source_weights[key].outputs[0].type.tensorType
        dims = [d.constant.size for d in wt.dimensions]
        if q:
            require(dims[-2:]==[1,1] and np.prod(dims)>32768,'unexpected kernel '+label)
            config.set_op_name(key,linear)
            params += int(np.prod(dims))
        blocks.append(dict(conv=i,label=label,shape=dims,name=key,q8=q))
    print('Compression plan',sum(b['q8'] for b in blocks),'INT8 kernels',params,'parameters',flush=True)
    require(model.__proxy__ is None,'source must stay unloaded')
    compressed = linear_quantize_weights(model,config)
    require(compressed.__proxy__ is None,'compression must skip model load')
    compressed.user_defined_metadata.update({'weight_quantization':'symmetric per-output-channel int8',
                                             'source_manifest_sha256':digest(base/'export.json')})
    desc = compressed.get_spec()
    require(spec.description.input==desc.description.input and spec.description.output==desc.description.output,
            'I/O changed')
    all_ops = ops(desc)
    counts = Counter(op.type for op in all_ops)
    qops = {op.outputs[0].name:op for op in all_ops if op.type=='constexpr_blockwise_shift_scale'}
    qconv = [op for op in all_ops if op.type == 'conv']
    require(len(qconv)==len(conv) and len(qops)==sum(b['q8'] for b in blocks),'compression count mismatch')
    require(not counts['pow'] and counts['rsqrt']==121 and counts['slice_by_index']==3,'broken graph')
    for b,op in zip(blocks,qconv):
        require((weight(op) in qops) == b['q8'], 'wrong layer '+b['label'])
        if b['q8']:
            layer = qops[weight(op)]
            scale = layer.inputs['scale'].arguments[0].value.type.tensorType
            data = layer.inputs['data'].arguments[0].value.type.tensorType
            require([d.constant.size for d in scale.dimensions]==[b['shape'][0],1,1,1],
                    'scale not per output channel '+str(scale))
            require([d.constant.size for d in data.dimensions]==b['shape'], 'quantized shape mismatch')
    path = out/name
    compressed.save(str(path))
    report = dict(source=meta['source'],revision=REV,checkpoint=SHA,script_sha256=digest(__file__),
                  base_export_sha256=digest(base/'export.json'),coremltools=ct.__version__,
                  seconds=round(time.monotonic()-t0,3),package=name,inputs=piece['inputs'],outputs=piece['outputs'],
                  ops=dict(sorted(counts.items())),quantized_parameters=params,quantized_kernels=len(qops),
                  original_parameters=meta['encoder_parameters'],policy='symmetric linear int8 per output channel',
                  files={str(f.relative_to(path)):dict(size=f.stat().st_size,sha256=digest(f))
                         for f in sorted(path.rglob('*')) if f.is_file()},plan=blocks)
    (out/'export.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Verified',len(qops),'per-channel kernels,',sum(v['size'] for v in report['files'].values()),
          'bytes in',report['seconds'],'s.',flush=True)

if __name__ == '__main__':
    run()
