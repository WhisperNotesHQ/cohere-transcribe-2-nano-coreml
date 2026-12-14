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

"""Offline reproduction of the decoder-only Nano v5 INT8 experiment."""
import argparse
from collections import Counter
import gc
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

REPOSITORY = "FluidInference/cohere-transcribe-2.0-nano-coreml"
REVISION = "1f1364dd1aec55b3daca0e01cb2f1795b7ffa133"
NAME = "cohere_decoder_cache_external_v5"
CROSS = "cohere_cross_kv.mlmodelc"
WEIGHT = "Data/com.apple.CoreML/weights/weight.bin"
SOURCE = {
    "Manifest.json": (617, "96925fb3d0bc91730ad787da1f38e28284802d82c94483acec52a44328a80a92"),
    "Data/com.apple.CoreML/model.mlmodel": (
        151379, "4ea5abb62373cd1f958059f43c940a456965227a88ea076dc603ce425e5ac17c"),
    WEIGHT: (151202112, "58fac465074686f129bc02b5e01412b36fe9f708c92f6d3006df6821a88968f2"),
}
# A separate experiment directory can optionally be passed to the unmodified SDK.
CROSS_FILES = {
    "analytics/coremldata.bin": (243, "d0a57fa09e967b8dc6cf4c7eee3f18573851e5fad59f88ec8d9342c87e544393"),
    "coremldata.bin": (708, "31d91870cebca71a254aaac74d610a9bfb5255a69e35314b0c4acaf1979fdf56"),
    "metadata.json": (4245, "1a6b24a3e0a9061e104950c7cb67f4aba648f8318973b8477b7ed9abc6392bff"),
    "model.mil": (22127, "3da561cffc85ae35d080fd3183a937de2d68f98b15a1b5904d47cc5bb928ed9f"),
    "weights/weight.bin": (16781184, "9bb78b81803bcbf2e4d194dfebf2e84a96359fc56d94404bab3a80b661d328d7"),
}
# Weight sizes, compiled weight hashes and reference compiled MIL hashes, respectively.
REFERENCE = {
    "original": (SOURCE[WEIGHT][0], SOURCE[WEIGHT][1],
                 "86eedd9c9cfd0b67947b7b240d50c0252e1f364511e8e6bd99d0997b78aaeefa"),
    "ffn": (113540928, "cfeea9d7384eefb4ca7d5c295cf1106d928bb95e789c206d5e83c436985aceb0",
            "e13f5e3efd580e73efd2251cb3b0b63f2ad15984d7c5e793819e8b8f0335589e"),
    "all": (75905984, "da29bc194b6bd56c978a711ba6d0170d13ab58ace0f0a13a948c34cb201a9227",
            "1a3ea23c3e796537b81d01cc8c7217086486bb223846b9d5ff1ab6f8a0179b43"),
}
CHANGES_SHA256 = "87b6e8a682e7993dc2b1c9faa97de146c7b87148c76319d17d6ad4e028d74d2e"
DEQUANT = "constexpr_affine_dequantize"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def copy_pinned(source, target, pins):
    """Copy only declared files. Verify the bytes we will actually open."""
    target.mkdir()
    for relative, (size, sha) in pins.items():
        src = source / relative
        require(src.is_file() and src.stat().st_size == size, "Wrong or missing input file " + relative)
        dst = target / relative
        dst.parent.mkdir(parents=True, exist_ok=True)
        with src.open("rb") as fi, dst.open("xb") as fo:
            shutil.copyfileobj(fi, fo, 1024 * 1024)
        require(dst.stat().st_size == size and digest(dst) == sha, "Wrong input bytes in " + relative)


def operations(spec):
    require(spec.specificationVersion == 8, "Expected Core ML specification version 8")
    functions = spec.mlProgram.functions
    require(set(functions) == {"main"}, "Unexpected function set")
    blocks = functions["main"].block_specializations
    require(len(blocks) == 1, "Expected one specialization")
    return list(next(iter(blocks.values())).operations)


def compute_types(ops):
    return [op.type for op in ops if op.type not in ("const", DEQUANT)]


def weights_to_compress(ops):
    # Match and verify the original experiment's shape filter explicitly.
    weights = {}
    for op in ops:
        if op.type != "const":
            continue
        value = op.outputs[0]
        shape = [int(d.constant.size) for d in value.type.tensorType.dimensions]
        if len(shape) == 2 and shape[0] * shape[1] > 250_000:
            weights[value.name] = (shape, op.attributes["name"].immediateValue.tensor.strings.values[0])
    expected = {"embed_weight_to_fp16": [16384, 1024]}
    ffn = set()
    shapes = {
        "self_attn_q": [1024, 1024], "self_attn_k": [512, 1024],
        "self_attn_v": [512, 1024], "self_attn_o": [1024, 1024],
        "encoder_attn_q": [1024, 1024], "encoder_attn_o": [1024, 1024],
        "mlp_up": [3072, 1024], "mlp_gate": [3072, 1024], "mlp_down": [1024, 3072],
    }
    for layer in range(4):
        for projection, shape in shapes.items():
            name = f"layers_{layer}_{projection}_proj_weight_to_fp16"
            expected[name] = shape
            if projection.startswith("mlp_"):
                ffn.add(name)
    require(weights == {k: (s, k) for k, s in expected.items()}, "Unexpected names or shapes")
    return weights, ffn


def convert(source_package, destination):
    import coremltools as ct
    import coremltools.optimize.coreml as cto

    require(ct.__version__ == "9.0", "Use coremltools 9.0 for this pinned experiment")
    from coremltools.optimize.coreml._post_training_quantization import PASS_REGISTRY, PassOption

    model = ct.models.MLModel(str(source_package), skip_model_load=True)
    base = model.get_spec()
    source_ops = operations(base)
    require(not any("dequantize" in op.type for op in source_ops), "Already compressed")
    weights, ffn = weights_to_compress(source_ops)
    changes = {
        "weights": weights,
        "original": {"version": base.specificationVersion, "ops": Counter(o.type for o in source_ops)},
        "ct": ct.__version__,
    }
    sequences = {"original": compute_types(source_ops)}
    cfg = cto.OpLinearQuantizerConfig(
        mode="linear_symmetric", dtype="int8", granularity="per_channel", weight_threshold=250_000)
    for tag, selected in (("ffn", ffn), ("all", set(weights))):
        # Start each variant from the uncompressed reference. Disable the default
        # pipeline because it can rewrite unrelated computational operations.
        table = cto.OptimizationConfig(op_name_configs={weights[k][1]: cfg for k in selected})
        opt = PASS_REGISTRY["compression::linear_quantize_weights"]
        opt.set_options([PassOption("config", table), PassOption("joint_compression", False)])
        program = ct.models.utils._apply_graph_pass(model, opt, return_pymil_prog=True)
        compressed = ct.models.utils._mil_convert(
            program, convert_to="mlprogram", convert_from="milinternal",
            specification_version=base.specificationVersion, compute_units=model.compute_unit,
            model_description=base.description, skip_model_load=True, main_pipeline=ct.PassPipeline.EMPTY)
        package = destination / (tag + ".mlpackage")
        compressed.save(str(package))
        spec = ct.utils.load_spec(str(package))
        require(spec.description.input == base.description.input and
                spec.description.output == base.description.output, "Changed interface")
        entries = operations(spec)
        deq = [o.outputs[0].name for o in entries if o.type == DEQUANT]
        require(Counter(deq) == Counter(k + "_quantized" for k in selected),
                "Wrong dequantization labels or multiplicities")
        sequences[tag] = compute_types(entries)
        require(sequences[tag] == sequences["original"], "Changed computational operation order")
        size = (package / WEIGHT).stat().st_size
        require(size == REFERENCE[tag][0], "Unexpected packed weight size")
        changes[tag] = dict(version=spec.specificationVersion, ops=Counter(x.type for x in entries),
                            dequantized=deq, bytes=size)
        del compressed, program
        gc.collect()
    write_json(destination / "changes.json", changes)
    require(digest(destination / "changes.json") == CHANGES_SHA256, "Conversion manifest drift")
    write_json(destination / "operation_sequences.json", sequences)


def compile_variants(dest, strict_mil, cross):
    compiled = dest / "compiled"
    compiled.mkdir()
    summary = {}
    for tag, (size, weight_sha, mil_sha) in REFERENCE.items():
        subprocess.run(["xcrun", "coremlcompiler", "compile", str(dest / (tag + ".mlpackage")),
                        str(compiled)], check=True)
        model = compiled / (tag + ".mlmodelc")
        weight = model / "weights/weight.bin"
        require(weight.stat().st_size == size and digest(weight) == weight_sha,
                "Compiled weight mismatch in " + tag)
        got = digest(model / "model.mil")
        summary[tag] = {"weight_sha256": weight_sha, "mil_sha256": got, "exact_mil": got == mil_sha}
        if strict_mil:
            require(got == mil_sha, "Different compiler MIL for " + tag)
        elif got != mil_sha:
            print("WARNING: compiled MIL differs from reference for", tag)
    if cross:
        sdk = dest / "sdk"
        sdk.mkdir()
        for tag in REFERENCE:
            folder = sdk / tag
            folder.mkdir()
            copy_pinned(cross, folder / CROSS, CROSS_FILES)
            shutil.copytree(compiled / (tag + ".mlmodelc"), folder / (NAME + ".mlmodelc"))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Local pinned v5 decoder .mlpackage directory")
    parser.add_argument("destination", type=Path, help="New directory under an existing parent")
    parser.add_argument("--compile", action="store_true", help="Compile with Xcode coremlcompiler")
    parser.add_argument("--strict-mil", action="store_true", help="Require exact compiled MIL hashes")
    parser.add_argument("--cross-kv", type=Path, help="Pinned cohere_cross_kv.mlmodelc for SDK staging")
    args = parser.parse_args()
    if (args.cross_kv or args.strict_mil) and not args.compile:
        parser.error("--strict-mil and --cross-kv require --compile")
    source = args.source.resolve(strict=True)
    cross = args.cross_kv.resolve(strict=True) if args.cross_kv else None
    dest = args.destination.absolute()
    for path in (source, cross):
        if path is not None:
            require(path.is_dir() and not dest.resolve().is_relative_to(path),
                    "Use a separate output location")
    dest.mkdir(mode=0o700, exist_ok=False)
    copy_pinned(source, dest / "original.mlpackage", SOURCE)
    convert(dest / "original.mlpackage", dest)
    compiled = compile_variants(dest, args.strict_mil, cross) if args.compile else {}
    write_json(dest / "receipt.json", {
        "repository": REPOSITORY, "revision": REVISION, "input": SOURCE,
        "changes_sha256": CHANGES_SHA256, "compiled": compiled,
        "sdk_staged": bool(cross), "cross_kv": CROSS_FILES if cross else {},
        "quantizer": "linear_symmetric per_channel int8",
        "package_weight_sha256": {tag: digest(dest / (tag + ".mlpackage") / WEIGHT) for tag in REFERENCE},
        "sequences_sha256": digest(dest / "operation_sequences.json"),
    })
    print("Conversion checks passed. Read receipt.json for compiler and staging status.")


if __name__ == "__main__":
    main()
