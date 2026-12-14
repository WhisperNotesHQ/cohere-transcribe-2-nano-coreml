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

"""Compare the INT8 package's actual stored kernels with the BF16 reference."""
from weights import HERE, np, json, require, digest, SHA
from coremltools.proto import Model_pb2, MIL_pb2
from coremltools.libmilstoragepython import _BlobStorageReader


class Stored:
    def __init__(self):
        q = HERE/'q8'
        self.meta = json.loads((q/'export.json').read_text())
        package = q / 'CohereEncoder.mlpackage'
        require(self.meta['checkpoint']==SHA,'source hash mismatch')
        for name, f in self.meta['files'].items():
            require(digest(package/name)==f['sha256'],'q8 file hash mismatch')
        d = package/'Data/com.apple.CoreML'
        model = Model_pb2.Model()
        model.ParseFromString((d/'model.mlmodel').read_bytes())
        ops = [op for block in model.mlProgram.functions['main'].block_specializations.values()
               for op in block.operations]
        self.vars = {op.outputs[0].name:op for op in ops if op.outputs}
        self.conv_ops = [op for op in ops if op.type=='conv']
        self.blob = _BlobStorageReader(str(d/'weights/weight.bin'))

    def read(self, value):
        typ = value.type.tensorType
        off = value.blobFileValue.offset
        require(value.blobFileValue.fileName == '@model_path/weights/weight.bin','missing weights')
        if typ.dataType == MIL_pb2.INT8:
            arr = self.blob.read_int8_data(off)
        else:
            require(typ.dataType==MIL_pb2.FLOAT16,'wrong dtype')
            arr = self.blob.read_fp16_data(off).view(np.float16)
        return arr.reshape([d.constant.size for d in typ.dimensions])
