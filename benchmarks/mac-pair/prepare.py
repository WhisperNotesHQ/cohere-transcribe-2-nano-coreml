"""Restore only the public test-clean audio used in the fixed-window comparison."""
from pathlib import Path
import argparse, csv, hashlib, io, json, re, subprocess, wave, zipfile

ZIP_SHA = "bda4d787f0947667831d245f53816ab62e9f47ea5ab05fee8820bb9e3932a6a4"
def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def table(z, name):
    return list(csv.DictReader(io.StringIO(z.read("Nano-v5-paired-audit/" + name + ".csv").decode())))

def decode(root, key, row):
    check(re.fullmatch(r"\d+-\d+-\d+", key), "Unexpected utterance ID")
    flac = root.joinpath(*key.split("-")[:2], key + ".flac")
    if "source_flac_sha256" in row:
        check(digest(flac.read_bytes()) == row["source_flac_sha256"], f"FLAC changed: {key}")
    p = subprocess.run(["flac", "--decode", "--silent", "--stdout", "--force-raw-format",
        "--endian=little", "--sign=signed", str(flac)], stdout=subprocess.PIPE, check=True, timeout=60)
    check(len(p.stdout) == int(row["frames"]) * 2 and digest(p.stdout) == row["pcm_sha256"],
          f"Unexpected PCM: {key}")
    return p.stdout

def restore(archive, root, out):
    check(digest(archive.read_bytes()) == ZIP_SHA, "Wrong paired audit archive")
    with zipfile.ZipFile(archive) as z:
        segments = table(z, "long-parts")
        warm = next(x for x in table(z, "samples") if x["sample_id"] == "en-c11")
        plan = [x for x in table(z, "schedule") if x["group"] == "L"]
    check(len(plan) == 34 and len(segments) == 184 and plan[0]["logical_id"] == "warm", "Schedule")
    start = decode(root, warm["source_key"], warm)
    combined = bytearray()
    for i, row in enumerate(segments, 1):
        check(int(row["segment_order"]) == i and int(row["lo"])*2 == len(combined), "Segment order")
        combined.extend(decode(root, row["utterance_id"], row))
        check(int(row["hi"])*2 == len(combined), "Incomplete part")
    check(len(combined) == 14447120*2, "Composite duration")
    out.mkdir(mode=0o700)
    manifest, offset = [], 0
    for i, row in enumerate(plan):
        uid = "warm" if i == 0 else f"part{i-1:02d}"
        lo, n = int(row["start_frame"]), int(row["frames"])
        check(lo == offset and int(row["request"]) == i, "Window gap")
        pcm = start if i == 0 else combined[lo*2:(lo+n)*2]
        stream = io.BytesIO()
        with wave.open(stream, "wb") as w:
            w.setparams((1, 2, 16000, n, "NONE", "not compressed"))
            w.writeframes(pcm)
        data = stream.getvalue()
        check(len(pcm) == 2*n and digest(data) == row["wav_sha256"], f"Window hash mismatch: {uid}")
        filename = uid + ".wav"
        (out/filename).write_bytes(data)
        manifest.append(dict(id=uid, file=filename, lang="en", frames=n, dur=n/16000, sha256=digest(data)))
        if i:
            offset += n
    check(offset == 14447120, "Missing windows")
    (out/"plan.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(f"{len(segments)+1} verified clips, 1 warm-up + {len(plan)-1} matched windows, {offset/16000:.3f} s")
if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("audit", type=Path)
    a.add_argument("test_clean", type=Path)
    a.add_argument("new_folder", type=Path)
    args = a.parse_args()
    restore(args.audit, args.test_clean.resolve(), args.new_folder)
