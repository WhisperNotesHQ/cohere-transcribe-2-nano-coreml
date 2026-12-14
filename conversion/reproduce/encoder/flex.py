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

"""One iOS18 enumerated-shape package, using the audited Q8 kernels, scales and masks."""
from collections import Counter
import json
import time
from weights import HERE, Weights, D, digest, require, np
import torch
torch.set_num_threads(2)
torch.set_num_interop_threads(2)
from graph import build
from storage import Stored
import coremltools as ct
from coremltools.converters.mil import Builder as mb
from coremltools.converters.mil.mil import types, get_new_symbol
from coremltools.proto import FeatureTypes_pb2

TIMES = [5,15,35]
MELS = [100*n+1 for n in TIMES]
M = MELS[-1]
T = (M+7)//8


class Flex:
    """Provide a symbolic sequence axis for the static graph without reordering its arithmetic."""
    def __init__(self,backend,archive):
        self.ops = backend
        self.archive = archive
        self.encoded_shape = None
        self.slices = 0
        self.rope = 0
        self.cn = 0

    def __getattr__(self,name):
        return getattr(self.ops,name)

    def conv(self,x,weight,**kw):
        if self.archive is not None:
            store = self.archive
            entry = store.meta['plan'][self.cn]
            op = store.conv_ops[self.cn]
            require(list(weight.shape)==entry['shape'],'weight shape progression')
            w = store.vars[op.inputs['weight'].arguments[0].name]
            if entry['q8']:
                require(w.type=='constexpr_blockwise_shift_scale' and 'offset' not in w.inputs,'Q8 layout')
                data = store.read(w.inputs['data'].arguments[0].value)
                scale = store.read(w.inputs['scale'].arguments[0].value)
                require(data.dtype==np.int8 and tuple(data.shape)==tuple(weight.shape) and scale.dtype==np.float16 and tuple(scale.shape)==(weight.shape[0],1,1,1),'Q8 type or scale')
                weight = self.ops.constexpr_blockwise_shift_scale(data=data,scale=scale)
            else:
                require(w.type=='const' and np.array_equal(
                    weight,store.read(w.attributes['val'])),'unquantized kernel changed')
        self.cn += 1
        return self.ops.conv(x=x,weight=weight,**kw)

    def reshape(self,x,shape,**kw):
        # In this graph every reshape carries exactly one temporal dimension,
        # even at the two intermediate subsampling rates.
        times = (M,(M+1)//2,(M+3)//4,T)
        require(sum(n in times for n in shape)==1,'unexpected temporal reshape '+str(shape))
        z = self.ops.reshape(x=x,shape=[-1 if d in times else d for d in shape],**kw)
        if shape==[1,1,1,T]:
            self.encoded_shape = self.ops.shape(x=z)
        return z

    def slice_by_index(self,x,begin,end,stride):
        require(stride == [1,2] and begin == [0,0], 'unexpected fixed slice')
        self.slices += 1
        return self.ops.slice_by_index(x=x,begin=[0,0],end=[1,0],stride=[1,2],end_mask=[False,True])

    def const(self,val):
        # graph.build explicitly const-embeds only cos and signed sin.
        require(val.shape==(1,1,D,T) and self.encoded_shape is not None,'unexpected position table')
        self.rope += 1
        return self.ops.slice_by_index(x=self.ops.const(val=val),begin=[0]*4,end=self.encoded_shape,
                                       end_mask=[True,True,True,False])


def validate(spec,order):
    ins = {}
    for value in spec.description.input:
        ma = value.type.multiArrayType
        shapes = [list(s.shape) for s in ma.enumeratedShapes.shapes]
        expect = [[1,t] + ([128] if value.name=='features' else []) for t in order]
        require(list(ma.shape)==expect[0] and shapes==expect,
                'bad enum '+str((value.name,list(ma.shape),shapes,expect)))
        ins[value.name] = {'default':list(ma.shape),'enumerated':shapes}
    require(set(ins)=={'features','feature_mask'},'bad input names')
    expected = {'timestamp_hidden','boundary_hidden','encoder_hidden'}
    outputs = {}
    for value in spec.description.output:
        ma = value.type.multiArrayType
        require(FeatureTypes_pb2.ArrayFeatureType.ArrayDataType.Name(ma.dataType)=='FLOAT16','output dtype')
        outputs[value.name] = list(ma.shape)
    require(set(outputs)==expected,'bad outputs')
    main = spec.mlProgram.functions['main']
    block = next(iter(main.block_specializations.values()))
    count = Counter(op.type for op in block.operations)
    for name, n in {'pow':0,'floor_div':0,'reduce_sum':0,'range_1d':0,'rsqrt':121,
                    'shape':1,'slice_by_index':5,'conv':222}.items():
        require(count[name]==n, 'unexpected op '+name+' '+str(count[name]))
    dims = {v.name:[d.WhichOneof('dimension') for d in v.type.tensorType.dimensions]
            for op in block.operations for v in op.outputs if v.name in expected}
    require(set(dims)==expected and all(ds==['constant','unknown','constant'] for ds in dims.values()),
            'output time axes must be symbolic '+str(dims))
    return dict(inputs=ins,outputs=outputs,output_dimensions=dims,operations=dict(sorted(count.items())))


def main():
    out = HERE/'flex'
    started = time.monotonic()
    reader = Weights()
    archive = Stored()
    backend = Flex(mb,archive)
    target = ct.target.iOS18
    frames = get_new_symbol()
    order = MELS
    @mb.program(input_specs=[mb.TensorSpec(shape=(1,frames,128),dtype=types.fp32),
                             mb.TensorSpec(shape=(1,frames),dtype=types.fp32)],opset_version=target)
    def program(features,feature_mask):
        out = build(backend,reader,M,0,24,features,feature_mask)
        return list(out.values())
    reader.finish()
    require((backend.slices,backend.rope,backend.cn)==(3,2,222),'graph count mismatch')
    print('graph built',round(time.monotonic()-started,3),flush=True)
    inputs = [ct.TensorType(name=key,dtype=np.float32,shape=ct.EnumeratedShapes(
                shapes=[(1,n)+suffix for n in order],default=(1,order[0])+suffix))
              for key,suffix in [('features',(128,)),('feature_mask',())]]
    ml = ct.convert(program, source='milinternal',inputs=inputs,convert_to='mlprogram',
                    minimum_deployment_target=target,compute_precision=ct.precision.FLOAT32,
                    pass_pipeline=ct.PassPipeline.EMPTY,skip_model_load=True)
    ml.author='Whisper Notes research'
    ml.license='Apache-2.0'
    ml.user_defined_metadata.update({k:str(v) for k,v in reader.meta.items()})
    ml.user_defined_metadata.update({'mel_frames':str(order),'default_seconds':str(5),
        'weight_quantization':'symmetric per-output-channel int8'})
    spec = ml.get_spec()
    result = validate(spec,order)
    require(result['operations'].get('constexpr_blockwise_shift_scale',0)==172,'multiple weights?')
    out.mkdir(parents=True,exist_ok=False)
    name = 'CohereEncoder.mlpackage'
    package = out/name
    ml.save(str(package))
    files = {str(p.relative_to(package)):dict(size=p.stat().st_size,sha256=digest(p))
             for p in sorted(package.rglob('*')) if p.is_file()}
    key = 'Data/com.apple.CoreML/weights/weight.bin'
    require(files[key]['size']==archive.meta['files'][key]['size'],'weight storage duplicated')
    result['same_weight_blob'] = files[key]['sha256']==archive.meta['files'][key]['sha256']
    result['source_q8_manifest'] = digest(HERE/'q8/export.json')
    result.update(**reader.meta,seconds=round(time.monotonic()-started,3),package=name,files=files,
                  version=ct.__version__,script_sha256=digest(__file__),
                  graph_sha256=digest(HERE/'graph.py'))
    (out/'export.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)

if __name__ == '__main__':
    main()
