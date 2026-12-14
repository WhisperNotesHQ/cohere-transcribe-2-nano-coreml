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

"""Data-only regression checks. Never invoke export workers or a predictor."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import run
import fingerprint as fp


class StaticChecks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)

    def test_recipe_and_staging(self):
        codes = run.recipe()
        self.assertEqual(set(codes), set(run.RECIPE))
        self.assertEqual(len(fp.ALLOW), 17)
        env = run.workers(self.tmp, codes)
        self.assertFalse({"HF_TOKEN", "TOKEN", "PYTHONPATH"} & set(env))
        self.assertEqual(env["HF_HUB_OFFLINE"], "1")
        for name in run.WORKERS:
            script = self.tmp / name
            tree = ast.parse(script.read_bytes())
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    imports = [a.name.split(".")[0] for a in n.names]
                elif isinstance(n, ast.ImportFrom):
                    imports = [n.module.split(".")[0]]
                else:
                    continue
                for mod in imports:
                    if mod in sys.stdlib_module_names or mod in {"numpy", "coremltools", "torch", "safetensors"}:
                        continue
                    self.assertTrue((script.parent / (mod + ".py")).is_file(), (name, mod))
        self.assertEqual(len(list(self.tmp.rglob("*.py"))), len(run.WORKERS))

    def test_input_pin_and_source_isolation(self):
        src = self.tmp / "input"
        src.mkdir()
        (src / "in.py").write_text("raise AssertionError()")
        (src / "allowed").write_bytes(b"OK")
        pin = {"allowed": (2, hashlib.sha256(b"OK").hexdigest())}
        with patch.object(run, "INPUTS", pin), patch("builtins.print"):
            stage = self.tmp / "stage"
            run.inputs(src, stage)
            self.assertEqual([p.name for p in (stage / "source").iterdir()], ["allowed"])
            self.assertEqual((stage / "source/allowed").read_bytes(), b"OK")
            (src / "allowed").write_bytes(b"NO")
            with self.assertRaises(ValueError):
                run.inputs(src)
            (src / "allowed").unlink()
            (src / "allowed").symlink_to(stage / "source/allowed")
            with self.assertRaises(ValueError):
                run.inputs(src)

    def test_output_guard(self):
        src, dst = self.tmp / "src", self.tmp / "dst"
        src.mkdir()
        with patch.object(run, "ROOT", self.tmp / "code"):
            self.assertEqual(run.output_root(src, dst), dst)
            self.assertEqual(run.output_root(src, dst), dst)
            (dst / "existing").write_text("keep")
            link = self.tmp / "redirect"
            link.symlink_to(dst)
            for path in (src, src / "nested", dst, link, run.ROOT, self.tmp):
                with self.assertRaises(ValueError):
                    run.output_root(src, path)
            self.assertEqual((dst / "existing").read_text(), "keep")

    def test_manifest_identity(self):
        path = self.tmp / "Manifest.json"
        for _ in range(2):
            model, weight = str(uuid.uuid4()), str(uuid.uuid4())
            entries = {}
            for k, name, desc in ((model, "model.mlmodel", "CoreML Model Specification"),
                                  (weight, "weights", "CoreML Model Weights")):
                entries[k] = dict(author="com.apple.CoreML", name=name,
                                  path="com.apple.CoreML/" + name, description=desc)
            obj = dict(fileFormatVersion="1.0.0", rootModelIdentifier=model, itemInfoEntries=entries)
            path.write_text(json.dumps(obj))
            fp.manifest(path)
        obj["rootModelIdentifier"] = weight
        path.write_text(json.dumps(obj))
        with self.assertRaises(ValueError):
            fp.manifest(path)
        path.write_text('{"fileFormatVersion":1, "fileFormatVersion":1}')
        with self.assertRaises(ValueError):
            fp.manifest(path)

    def test_static_graph_and_weight_checks(self):
        mil, pb = fp.schema()
        model = pb.Model()
        model.specificationVersion = 9
        model.description.metadata.userDefined[fp.DATE] = "2026-01-02"
        op = model.mlProgram.functions["main"].block_specializations["CoreML8"].operations.add()
        op.type = "constexpr_blockwise_shift_scale"
        inline = op.inputs["data"].arguments.add().value
        for value in (inline, op.attributes["val"]):
            value.blobFileValue.fileName = "@model_path/weights/weight.bin"
            value.blobFileValue.offset = 64
            t = value.type.tensorType
            t.rank = 1
            t.dataType = mil.INT8
            t.dimensions.add().constant.size = 4
        m, w = self.tmp / "s", self.tmp / "w"
        raw = bytes(64) + struct.pack("<IIQQ", 0xDEADBEEF, 4, 4, 128) + bytes(40) + b"abcd"
        w.write_bytes(raw)

        def inspect():
            m.write_bytes(model.SerializeToString())
            return fp.graph(m, w)

        r = inspect()
        self.assertEqual((r["stored_records"], r["references"]), (1, 2))
        model.description.metadata.userDefined[fp.DATE] = "2026-06-01"
        self.assertEqual(inspect(), r)
        op.type = "const"
        self.assertNotEqual(inspect()["spec_sha256"], r["spec_sha256"])
        op.type = "constexpr_blockwise_shift_scale"
        w.write_bytes(raw[:-1] + b"x")
        self.assertNotEqual(inspect()["tensor_set_sha256"], r["tensor_set_sha256"])
        w.write_bytes(raw[:-1])
        with self.assertRaises(ValueError):
            inspect()
        w.write_bytes(raw)
        inline.type.tensorType.dataType = mil.FLOAT16
        with self.assertRaises(ValueError):
            inspect()
        inline.type.tensorType.dataType = mil.INT8
        inline.blobFileValue.fileName = "@model_path/other.bin"
        with self.assertRaises(ValueError):
            inspect()

    def test_collect_and_publish_policy(self):
        ref = fp.read_json(ROOT / "reference.json")
        for ok in (True, False):
            actual = copy.deepcopy(ref)
            if not ok:
                actual["packages"]["NanoBoundary"]["weights"]["bytes"] -= 1

            def dummy_steps(work, env):
                for name, path in run.PRODUCTS.items():
                    for part in fp.PARTS:
                        f = work / path / (name + ".mlpackage") / part
                        f.parent.mkdir(parents=True, exist_ok=True)
                        f.write_bytes(b"test")
                for name in fp.AUX:
                    f = work / ("alignment/out" if name in ("NanoCTC.bf16", "ctc_vocab.json") else "assets") / name
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_bytes(b"test")
                return {}

            src = self.tmp / "source"
            src.mkdir(exist_ok=True)
            output = self.tmp / str(ok)
            with patch.object(run, "ROOT", self.tmp / "recipe"), patch.object(run, "inputs"), \
                    patch.object(run, "workers", return_value={}), patch.object(run, "generate", dummy_steps), \
                    patch.object(fp, "inspect", return_value=actual), patch("builtins.print"):
                if ok:
                    run.export(src, output, {}, {}, ref)
                else:
                    with self.assertRaises(ValueError):
                        run.export(src, output, {}, {}, ref)
            report = fp.read_json(output / "receipt.json")
            self.assertIs(report["verified"], ok)
            self.assertEqual(set(report["files"]), fp.ALLOW)
            self.assertEqual({p.name for p in output.iterdir()}, {"receipt.json", "model" if ok else "different"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
