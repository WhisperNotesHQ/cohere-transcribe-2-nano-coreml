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

"""Static verification. Does not import the Core ML runtime, Torch or a predictor."""
import datetime
from hashlib import sha256, file_digest
import json
import math
from pathlib import Path
import struct
import sys
import sysconfig
import types
import uuid

PACKAGES = ("CohereEncoder", "NanoCrossKV", "NanoDecoderStep", "NanoBoundary")
AUX = ("NanoCTC.bf16", "ctc_vocab.json", "tokenizer.json", "cohere_v2.json", "mel_filters.bin")
PARTS = ("Manifest.json", "Data/com.apple.CoreML/model.mlmodel",
         "Data/com.apple.CoreML/weights/weight.bin")
ALLOW = set(AUX) | {name + ".mlpackage/" + part for name in PACKAGES for part in PARTS}
DATE = "com.github.apple.coremltools.conversion_date"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_json(path):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate JSON key")
        return obj
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def record(path):
    with path.open("rb") as f:
        return {"bytes": path.stat().st_size, "sha256": file_digest(f, "sha256").hexdigest()}


def schema():
    # Import only Apple's generated protobuf classes from the active environment.
    # Keep this process separate from the exporter subprocesses.
    if "coremltools" not in sys.modules:
        top = types.ModuleType("coremltools")
        top.__path__ = [str(Path(sysconfig.get_path("purelib")) / "coremltools")]
        sys.modules["coremltools"] = top
    from coremltools.proto import MIL_pb2, Model_pb2
    return MIL_pb2, Model_pb2


def manifest(path):
    require(path.stat().st_size <= 8192, "unexpected manifest size")
    obj = read_json(path)
    require(set(obj) == {"fileFormatVersion", "itemInfoEntries", "rootModelIdentifier"}
            and obj["fileFormatVersion"] == "1.0.0", "unknown package format")
    entries = obj["itemInfoEntries"]
    require(len(entries) == 2, "unexpected item count")
    expected = {"weights": "CoreML Model Weights", "model.mlmodel": "CoreML Model Specification"}
    for ident, entry in entries.items():
        require(str(uuid.UUID(ident)) == ident.lower(), "invalid package identifier")
        k = entry["name"]
        require(entry == dict(author="com.apple.CoreML", name=k, path="com.apple.CoreML/" + k,
                              description=expected.pop(k)), "unexpected package data")
    require(not expected and entries[obj["rootModelIdentifier"]]["name"] == "model.mlmodel",
            "invalid root model identifier")


def normalized(spec):
    # Keep every other field including exporter versions, functions and data offsets.
    if spec.description.HasField("metadata"):
        meta = spec.description.metadata.userDefined
        if DATE in meta:
            require(datetime.date.fromisoformat(meta[DATE]).isoformat() == meta[DATE],
                    "invalid conversion date")
            del meta[DATE]
    return sha256(spec.SerializeToString(deterministic=True)).hexdigest()


def graph(model_path, weight_path):
    mil, pb = schema()
    require(model_path.stat().st_size < 4_000_000, "unexpected model size")
    obj = pb.Model.FromString(model_path.read_bytes())
    require(obj.WhichOneof("Type") == "mlProgram", "expected ML Program")
    kinds = {mil.FLOAT16: (1, 2), mil.FLOAT32: (2, 4), mil.INT8: (4, 1)}
    size = weight_path.stat().st_size
    refs = 0
    tensors = {}
    with weight_path.open("rb") as raw:
        for name, fn in sorted(obj.mlProgram.functions.items()):
            require(len(fn.block_specializations) == 1, "unexpected number of blocks")
            for op in next(iter(fn.block_specializations.values())).operations:
                require(not op.blocks and "pow" not in op.type and "custom" not in op.type,
                        "unexpected operation")
                values = list(op.attributes.values())
                values.extend(arg.value for inp in op.inputs.values() for arg in inp.arguments
                              if arg.HasField("value"))
                for value in values:
                    if not value.HasField("blobFileValue"):
                        continue
                    refs += 1
                    ref = value.blobFileValue
                    require(ref.fileName == "@model_path/weights/weight.bin", "external weight")
                    pos = ref.offset
                    require(64 <= pos <= size - 64 and pos % 64 == 0, "invalid record offset")
                    desc = value.type.tensorType
                    typ, width = kinds[desc.dataType]
                    dims = [d.constant.size for d in desc.dimensions]
                    require(len(dims) == desc.rank and all(d > 0 for d in dims), "bad shape")
                    raw.seek(pos)
                    magic, code, length, start = struct.unpack("<IIQQ", raw.read(24))
                    require(magic == 0xDEADBEEF and code == typ and length == width * math.prod(dims)
                            and start == pos + 64 and start + length <= size, "invalid weight record")
                    if pos not in tensors:
                        raw.seek(start)
                        tensors[pos] = sha256(raw.read(length)).digest()
    # This extra unordered digest helps distinguish repacking from changed tensor bytes.
    # Only equality of the full normalized spec AND the exact weight file passes verification.
    return dict(spec_sha256=normalized(obj), references=refs, stored_records=len(tensors),
                tensor_set_sha256=sha256(b"".join(sorted(tensors.values()))).hexdigest(),
                weights=record(weight_path))


def inspect(root):
    require(root.is_dir() and not root.is_symlink(), "not a model directory")
    dirs = {parent.as_posix() for rel in ALLOW for parent in Path(rel).parents if parent != Path(".")}
    files = set()
    seen_dirs = set()
    for p in root.rglob("*"):
        rel = p.relative_to(root).as_posix()
        require(not p.is_symlink(), "symbolic link")
        if p.is_dir():
            seen_dirs.add(rel)
        else:
            require(p.is_file() and p.stat().st_nlink == 1, "special file or hard link")
            files.add(rel)
    require(files == ALLOW and seen_dirs == dirs, "unexpected payload layout")
    result = {"format": 1, "packages": {}, "auxiliary": {f: record(root / f) for f in AUX}}
    for name in PACKAGES:
        base = root / (name + ".mlpackage")
        manifest(base / PARTS[0])
        result["packages"][name] = graph(base / PARTS[1], base / PARTS[2])
    return result


def compare(actual, expected):
    if actual == expected:
        return
    for k in PACKAGES:
        row = actual["packages"][k]
        changed = [field for field, value in row.items() if expected["packages"][k][field] != value]
        if changed:
            print(k, "different", ", ".join(changed), file=sys.stderr)
    for f in AUX:
        if actual["auxiliary"][f] != expected["auxiliary"][f]:
            print(f, "different", file=sys.stderr)
    raise ValueError("generated payload differs from reference")
