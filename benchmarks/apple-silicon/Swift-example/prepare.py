"""Build the standalone Mac Swift example using a local copy of the public archive."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent / "Decoder-study"
TEMPLATE = STUDY / "templates/M5"
PROGRAMS = ("Alignment", "Audio", "BlockCall", "Buffer", "Forward", "LiveState", "Model",
            "Projection", "SafeReplay", "Specialized", "Text", "Timing", "TimingVocabulary")
WEIGHTS = "3117ac87ef64128f80d73f519bd2e2f0238086989f8740f491d21bfa76a5bbed"
ARCHIVE = "978146f4df1c52f6ea76775f37abbeb07a6067a3c899604d73b495ec64ad60cd"

def need(valid, message):
    if not valid:
        raise ValueError(message)

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()

def files():
    src = [STUDY / "Sources" / (name + ".swift") for name in PROGRAMS]
    required = [STUDY / "kit/pins.json", TEMPLATE / "assets.json", TEMPLATE / "design.json",
                TEMPLATE / "Frontier.mlpackage/Manifest.json",
                TEMPLATE / "Frontier.mlpackage/Data/com.apple.CoreML/model.mlmodel"]
    return src + required

def check_sources():
    lines = (HERE / "INPUTS.sha256").read_text().splitlines()
    pins = {key: h for h,key in (line.split("  ",1) for line in lines)}
    required = files() + [HERE / "Nano.swift"]
    need(len(pins)==len(required)==len(lines), "Unexpected source inventory")
    for path in required:
        key = path.relative_to(HERE.parent).as_posix()
        need(path == path.resolve() and digest(path) == pins.get(key), "Changed source " + key)

def program(path):
    sources = [p for p in files() if p.suffix==".swift"] + [HERE / "Nano.swift"]
    subprocess.run(["xcrun","swiftc","-O","-whole-module-optimization","-swift-version","5",
                    "-target","arm64-apple-macosx15.0","-parse-as-library",*sources,
                    "-o",path / "nano"],check=True)

def compile_model(source, target):
    subprocess.run(["xcrun","coremlcompiler","compile",source,target],check=True)
    compiled = target / (source.stem + ".mlmodelc")
    need((compiled/"model.mil").is_file(), "Compiler produced no model")
    return compiled

def extract(archive, model, packages):
    pins = json.loads((STUDY / "kit/pins.json").read_bytes())["wn"]
    need(archive.is_file() and archive.stat().st_size < 520_000_000 and
         digest(archive)==pins["archive_sha256"]==ARCHIVE,
         "Expected the unmodified Whisper Notes Nano ZIP listed in the example README")
    with zipfile.ZipFile(archive) as z:
        for rel,h in pins["model"].items():
            need(".." not in Path(rel).parts and not Path(rel).is_absolute(), "Invalid asset name")
            item=z.getinfo("cohere-transcribe-2-nano-coreml/model/"+rel)
            need(item.file_size<=520_000_000 and not stat.S_ISLNK(item.external_attr >> 16), "Invalid asset")
            out=(packages if "/" in rel else model) / rel
            out.parent.mkdir(exist_ok=True,parents=True)
            with z.open(item) as f, out.open("xb") as stream:
                shutil.copyfileobj(f,stream,1048576)
            need(digest(out)==h, "Unexpected model contents")

def models(archive, root, packages):
    model = root / "data/model"
    model.mkdir(parents=True)
    extract(archive,model,packages)
    for name in ("CohereEncoder","NanoCrossKV","NanoDecoderStep","NanoBoundary"):
        compile_model(packages / (name + ".mlpackage"),model)
    dest = root / "compare/twin/search/inputs"
    dest.mkdir(parents=True)
    shutil.copyfile(TEMPLATE / "design.json", dest / "design.json")
    expected = json.loads((TEMPLATE / "assets.json").read_bytes())
    graph = packages / "Frontier.mlpackage"
    for rel in ("Manifest.json", "Data/com.apple.CoreML/model.mlmodel"):
        path=graph/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(TEMPLATE / "Frontier.mlpackage" / rel,path)
    data = graph / "Data/com.apple.CoreML"
    need(digest(data/"model.mlmodel")==expected["spec"], "Unexpected decoder graph")
    origin = model / "NanoDecoderStep.mlmodelc/weights/weight.bin"
    need(digest(origin)==expected["weights"]==WEIGHTS, "Unexpected decoder weights")
    (data/"weights").mkdir()
    shutil.copyfile(origin,data/"weights/weight.bin")
    extra=compile_model(graph,dest)
    need(digest(extra/"weights/weight.bin")==WEIGHTS, "Compiler changed decoder weights")

def run(archive,destination):
    need(sys.platform=="darwin" and platform.machine()=="arm64", "Requires Apple silicon")
    need(int(platform.mac_ver()[0].split(".")[0])>=15, "Requires macOS 15 or later")
    check_sources()
    out=destination.absolute()
    need(out.parent.is_dir() and not os.path.lexists(out), "Choose a new output directory under an existing folder")
    os.umask(0o077)
    archive=archive.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="wn-build-",dir=out.parent) as folder:
        path=Path(folder)
        runtime=path/"runtime"
        runtime.mkdir()
        program(runtime)
        models(archive,runtime,path/"packages")
        need(not os.path.lexists(out), "Destination appeared during build")
        runtime.rename(out)
    print("Ready",out / "nano")

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive",type=Path)
    cli.add_argument("output",type=Path)
    args=cli.parse_args()
    try:
        run(args.archive,args.output)
    except (ValueError,OSError,zipfile.BadZipFile,subprocess.CalledProcessError) as exc:
        cli.exit(1,"Preparation stopped. "+str(exc)+"\n")
