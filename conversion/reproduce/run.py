#!/usr/bin/env python3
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

"""Offline, fresh-directory conversion and static verification of the Nano flex recipe."""
import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import fingerprint as fp
from fingerprint import require

MODEL = "CohereLabs/cohere-transcribe-2.0-nano"
REVISION = "bb5db01cc62986c11ea68c7e141ca95a262cc35b"
INPUTS = {
    "model.safetensors": (912147414, "4b59b6cec716eb988ac7e2e519293d42c5ddd6c615f58914849508f6d2bedc14"),
    "config.json": (1936, "257e3681520efc671c34dc065cb04efdb93cb0688ace7654ea2662e5ee506d95"),
    "processor_config.json": (1187, "c6b8badb39b4621af0348edf9c2fca088ff178d8b6e664933c5023ced493b773"),
    "tokenizer.json": (1816684, "e1d0e811976d86979b8d4320d26b52c626b45588b1d9bb39846613bdb054fee5"),
    "alignment_tokenizer/tokenizer.json": (1639617, "f8cc0473d6eddf38289a2084c3a12bbf211911ff95819fe5f3ee43c113bb1587"),
}
REFERENCE = "d230584cf3efcc1ceb562cfd3e4222acdbcd9d53a64908e1b2a9d7df8079203d"
STEPS = ("assets.py", "encoder/export.py", "encoder/quantize.py", "encoder/flex.py",
         "decoder/export.py", "decoder/quantize.py", "decoder/prefill.py", "alignment/export.py")
WORKERS = STEPS + ("encoder/weights.py", "encoder/graph.py", "encoder/storage.py",
                   "decoder/decode_model.py", "alignment/heads.py")
RECIPE = WORKERS + ("run.py", "fingerprint.py", "requirements-lock.txt", "reference.json")
PRODUCTS = {"CohereEncoder": "encoder/flex", "NanoCrossKV": "decoder/flex",
            "NanoDecoderStep": "decoder/flex", "NanoBoundary": "alignment/out"}
LAUNCH = """import runpy, sys
from pathlib import Path
path = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(path.parent))
sys.argv = [str(path)]
runpy.run_path(str(path), run_name="__main__")
"""


def recipe():
    out = {}
    for name in RECIPE:
        f = ROOT / name
        require(f.is_file() and f.resolve() == f, "missing or linked script " + name)
        out[name] = fp.record(f)["sha256"]
    require(out["reference.json"] == REFERENCE, "reference fingerprint changed")
    return out


def environment():
    require(not sys.flags.optimize and sys.flags.isolated, "invoke Python with -IB, without -O")
    require(sys.version_info[:2] == (3, 12) and sys.byteorder == "little",
            "expected little-endian CPython 3.12")
    required = dict(line.split("==") for line in
                    (ROOT / "requirements-lock.txt").read_text(encoding="utf-8").splitlines() if line)
    actual = {k: version(k) for k in required}
    different = [k for k in actual if actual[k] != required[k]]
    require(not different, "package version mismatch: " + ", ".join(different))
    return dict(python=platform.python_version(), unicode=unicodedata.unidata_version,
                os=platform.system(), macos=platform.mac_ver()[0], machine=platform.machine(),
                packages=actual)


def inputs(source, stage=None):
    """Copy only the five named upstream assets. Never import anything from the snapshot."""
    source = source.resolve(strict=True)
    require(source.is_dir(), "expected input directory")
    for rel, (size, expected) in INPUTS.items():
        path = source / rel
        require(path.resolve() == path and path.is_file() and path.stat().st_size == size,
                "missing, linked or wrong size: " + rel)
        if stage:
            dest = stage / "source" / rel
            dest.parent.mkdir(exist_ok=True, parents=True)
            with path.open("rb") as f, dest.open("xb") as target:
                shutil.copyfileobj(f, target, length=4 * 1024 * 1024)
            dest.chmod(0o400)
            path = dest
        require(fp.record(path) == {"bytes": size, "sha256": expected},
                "bad input digest: " + rel)
    print("Verified", MODEL, REVISION, "5 files", flush=True)


def output_root(source, out):
    require(not out.is_symlink(), "output symlink")
    out = out.resolve()
    source = source.resolve(strict=True)
    for base in (ROOT, source):
        require(not out.is_relative_to(base) and not base.is_relative_to(out),
                "output and source/code directories must not overlap")
    if out.exists():
        require(out.is_dir() and not any(out.iterdir()), "output must be empty")
    else:
        out.mkdir(parents=True)
    return out


def workers(work, codes):
    for rel in WORKERS:
        dest = work / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / rel, dest)
        require(fp.record(dest)["sha256"] == codes[rel], "script mismatch: " + rel)
    env = dict(PATH="/usr/bin:/bin:/usr/sbin:/sbin", LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8",
               HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PIP_NO_INDEX="1",
               PYTHONDONTWRITEBYTECODE="1", NUMEXPR_NUM_THREADS="2", OMP_NUM_THREADS="2",
               MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2", VECLIB_MAXIMUM_THREADS="2")
    for name in ("HOME", "TMPDIR", "XDG_CACHE_HOME", "TORCH_HOME"):
        path = work / name.lower()
        path.mkdir()
        env[name] = str(path)
    env["CFFIXED_USER_HOME"] = env["HOME"]
    return env


def generate(work, env):
    timings = {}
    for name in STEPS:
        print("Starting", name, flush=True)
        before = time.monotonic()
        subprocess.run([sys.executable, "-I", "-B", "-c", LAUNCH, str(work / name)],
                       cwd=work, env=env, check=True)
        timings[name] = round(time.monotonic() - before, 3)
    return timings


def collect(work):
    dest = work / "model"
    dest.mkdir()
    for name, folder in PRODUCTS.items():
        pkg = name + ".mlpackage"
        (work / folder / pkg).rename(dest / pkg)
    for name in fp.AUX:
        folder = "alignment/out" if name in ("NanoCTC.bf16", "ctc_vocab.json") else "assets"
        (work / folder / name).rename(dest / name)
    return dest


def save(path, obj):
    with path.open("x", encoding="utf-8") as out:
        out.write(json.dumps(obj, sort_keys=True, indent=2) + "\n")


def export(source, out, env_info, codes, ref):
    out = output_root(source, out)
    with tempfile.TemporaryDirectory(prefix=".work-", dir=out) as folder:
        work = Path(folder)
        inputs(source, work)
        env = workers(work, codes)
        timings = generate(work, env)
        payload = collect(work)
        actual = fp.inspect(payload)
        unchanged = actual == ref
        receipt = dict(model=MODEL, revision=REVISION, source=INPUTS, environment=env_info,
                       recipe=codes, seconds=timings, normalized=actual, verified=unchanged,
                       files={k: fp.record(payload / k) for k in sorted(fp.ALLOW)})
        # Preserve a differing conversion for diagnosis, but never label it as verified.
        folder_name = "model" if unchanged else "different"
        target = out / folder_name
        require(not target.exists() and not target.is_symlink(), "output changed during conversion")
        save(work / "receipt.json", receipt)
        payload.rename(target)
        with (work / "receipt.json").open("rb") as src, (out / "receipt.json").open("xb") as dst:
            shutil.copyfileobj(src, dst)
        fp.compare(actual, ref)
    print("PASS 17 files, matching normalized graphs and exact weights", flush=True)


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("verify").add_argument("--model", type=Path, required=True)
    for name in ("check", "export"):
        sub = commands.add_parser(name)
        sub.add_argument("--source", type=Path, required=True)
        if name == "export":
            sub.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    codes = recipe()
    ref = fp.read_json(ROOT / "reference.json")
    if args.command == "verify":
        fp.compare(fp.inspect(args.model), ref)
        print("PASS 17 files, matching normalized graphs and exact weights")
        return
    versions = environment()
    print(json.dumps(versions, sort_keys=True), flush=True)
    if args.command == "check":
        inputs(args.source)
    else:
        export(args.source, args.out, versions, codes, ref)


if __name__ == "__main__":
    main()
