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

"""Add causal draft verification to a Nano flex export, without a second decoder."""
import argparse
import json
import sys
import hashlib
from pathlib import Path
import gc
import tempfile
import shutil
root=Path(__file__).resolve().parent
sys.path[:0]=[str(root),str(root/'reproduce/decoder')]
import decode_model as d
from verify import Verify
from quantize import quantize
import coremltools as ct
import numpy as np
sys.path.append(str(root/'reproduce'))
import run as recipe
import fingerprint as fp
from check import verify as validate_preview

def digest(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def check(ok,msg):
    if not ok:raise ValueError(msg)

def build(source,base,out):
    check(__debug__ and ct.__version__=='9.0','use coremltools 9.0 without -O')
    recipe.environment()
    recipe.recipe()
    recipe.inputs(source)
    fp.compare(fp.inspect(base),fp.read_json(root/'reproduce/reference.json'))
    d.SOURCE=source
    d.CKPT=source/'model.safetensors'
    check(digest(source/'config.json')=='257e3681520efc671c34dc065cb04efdb93cb0688ace7654ea2662e5ee506d95','config mismatch')
    name='NanoDecoderStep.mlpackage'
    model=base/name
    rel=Path('Data/com.apple.CoreML')
    check(not out.exists() and all(not out.is_relative_to(p) for p in (base,source,root)), 'use a new output directory outside inputs')
    out.parent.mkdir(exist_ok=True,parents=True)
    engine=d.DecoderStep(d.read_weights()).eval()
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        tmp=Path(tmp)
        fn=ct.utils.MultiFunctionDescriptor()
        for key in ('main','prefill'):
            fn.add_function(str(model),key,key)
        for width,key in [(48,'verify'),(128,'verify128')]:
            inputs=(d.torch.zeros(width,dtype=d.torch.int32),*d.demo_inputs()[4:])
            module=Verify(engine,width).eval()
            traced=d.torch.jit.trace(module,inputs,strict=False,check_trace=False)
            ml=ct.convert(traced,convert_to='mlprogram',skip_model_load=True,
                minimum_deployment_target=ct.target.iOS17,
                inputs=[ct.TensorType(name=k,shape=tuple(value.shape),dtype=np.int32 if i==0 else np.float16)
                        for i,(k,value) in enumerate(zip(('prompt','cross_keys','cross_values','cross_bias'),inputs))],
                outputs=[ct.TensorType(name=k,dtype=np.int32 if k=='winners' else np.float16)
                        for k in ('winners','new_keys','new_values')],compute_precision=ct.precision.FLOAT16)
            ml.author='Whisper Notes research'
            ml.user_defined_metadata['upstream_revision']=d.REV
            ml.user_defined_metadata['checkpoint_sha256']=d.SHA
            pkg=key+'.mlpackage'
            ml.save(str(tmp/pkg))
            del traced,ml,module
            gc.collect()
            quantize(tmp/pkg,tmp/'int8')
            fn.add_function(str(tmp/'int8'/pkg),'main',key)
            gc.collect()
        fn.default_function_name='main'
        merged=tmp/name
        ct.utils.save_multifunction(fn,str(merged))
        weight=rel/'weights/weight.bin'
        added=(merged/weight).stat().st_size-(model/weight).stat().st_size
        check(0 < added < 128*1024,'possible duplicated decoder weights')
        staging=tmp/'verified'
        for artifact in sorted(fp.ALLOW):
            src=(tmp if artifact.startswith(name+'/') else base)/artifact
            dest=staging/artifact
            dest.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(src,dest)
        validate_preview(staging)
        check(not out.exists() and not out.is_symlink(), 'output changed during conversion')
        staging.rename(out)
        print(json.dumps(dict(weights_delta_bytes=added,decoder_weight_sha256=digest(out/name/weight),
            graph_sha256=digest(out/name/rel/'model.mlmodel'),checkpoint=d.SHA),indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for field in ('source','base','out'):parser.add_argument('--'+field,required=True,type=Path)
    args=parser.parse_args()
    check(not args.out.is_symlink() and not args.base.is_symlink(), 'linked path')
    build(args.source.resolve(),args.base.resolve(),args.out.resolve())
