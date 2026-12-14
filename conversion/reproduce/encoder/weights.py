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

"""Only the pinned local public checkpoint is read. No HF loader or pickle."""
import hashlib
import json
import os
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "source"
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "2"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["TMPDIR"] = str(HERE / "tmp")
os.environ["HOME"] = str(HERE / "home")
os.environ["XDG_CACHE_HOME"] = str(HERE / "home/cache")
for key in ("TMPDIR", "HOME", "XDG_CACHE_HOME"):
    Path(os.environ[key]).mkdir(parents=True, exist_ok=True)
import numpy as np

SHA = '4b59b6cec716eb988ac7e2e519293d42c5ddd6c615f58914849508f6d2bedc14'
CONFIG = '257e3681520efc671c34dc065cb04efdb93cb0688ace7654ea2662e5ee506d95'
# Digest of the public equation reference used when designing this conversion. No code is loaded.
HF = '220a344c940f7adc8ee9195f7728d3c310fb084f7f24d41b88b8000e09193865'
REV = 'bb5db01cc62986c11ea68c7e141ca95a262cc35b'
MODEL = 'CohereLabs/cohere-transcribe-2.0-nano'
EPS = 2.44140625e-10
BN_EPS = 1e-5
H, HEADS, D, FF = 768, 8, 96, 2304


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


class Weights:
    def __init__(self):
        checkpoint = SOURCE / 'model.safetensors'
        require(checkpoint.stat().st_size == 912147414 and digest(checkpoint) == SHA,
                'wrong original model.safetensors')
        require(digest(SOURCE / "config.json") == CONFIG, "config mismatch")
        with open(checkpoint, 'rb') as stream:
            size = struct.unpack('<Q', stream.read(8))[0]
            require(size < 10_000_000, "invalid header")
            header = json.loads(stream.read(size))
            self.start = stream.tell()
        self.data = np.memmap(checkpoint, mode='r', dtype=np.uint8)
        self.used = set()
        self.info = {k: v for k,v in header.items() if k.startswith('encoder.') and
                     not k.endswith('.num_batches_tracked')}
        self.meta = dict(source=MODEL, revision=REV, checkpoint=SHA, config=CONFIG, hf_reference=HF,
                         encoder_tensors=len(self.info),
                         encoder_parameters=sum(int(np.prod(v['shape'])) for v in self.info.values()))
        require(len(self.info) == 24*33 + 13, 'unexpected number of tensors ' + str(len(self.info)))

    def __call__(self, key):
        key = 'encoder.' + key
        spec = self.info[key]
        self.used.add(key)
        a,b = spec['data_offsets']
        require(spec['dtype'] == 'BF16' and np.prod(spec['shape'])*2 == b-a, 'not BF16 ' + key)
        bits = np.frombuffer(self.data, dtype='<u2', offset=self.start+a, count=(b-a)//2)
        return (bits.astype('<u4') << np.uint32(16)).view('<f4').reshape(spec['shape'])

    def finish(self):
        missing = set(self.info) - self.used
        require(not missing, 'missing original tensors ' + str(sorted(missing)[:4]))


def rope(frames):
    freq = 1.0 / (10000.0 ** (np.arange(0, D, 2, dtype=np.float32) / D))
    angles = np.arange(frames, dtype=np.float32)[None, :] * freq[:,None]
    c = np.cos(angles)
    s = np.sin(angles)
    return np.vstack((c,c))[None,None], np.vstack((-s,s))[None,None]
