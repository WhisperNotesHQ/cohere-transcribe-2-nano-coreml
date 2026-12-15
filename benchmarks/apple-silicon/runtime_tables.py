"""Recreate the runtime note and flat measurement tables from the audited Decoder-study folder."""
# Copyright 2026 Whisper Notes. Apache-2.0
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
from statistics import median

DEVICES = {"M5": "M5 MacBook Air", "A14": "iPhone 12 mini"}
ARMS = {"M5": ("b", "2"), "A14": ("x", "1")}

def read(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))

def csv_text(rows):
    f = StringIO(newline="")
    writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue()

def get(path, device, name):
    folder = path/"results"/device/name
    labels = json.loads((folder/"revealed/key.json").read_bytes())["map"]
    by_arm = {arm: [] for arm in labels.values()}
    for row in read(folder/"process.csv"):
        assert row["device"] == device and row["study"] == name
        by_arm[labels[row["code"]]].append(row)
    for group in by_arm.values():
        group.sort(key=lambda r: int(r["block"]))
        assert [int(r["block"]) for r in group] == list(range(8))
    effects = {(x["a"], x["b"]): x for x in read(folder/"revealed/effects.csv") if x["metric"] == "run_ms"}
    checks = {(x["a"], x["b"]): x for x in read(folder/"revealed/differences.csv")}
    return by_arm, effects, checks

def summary(folder, device, name, a, b):
    groups, effects, checks = get(folder, device, name)
    e = effects[a, b]
    d = checks[a, b]
    def column(label, metric):
        return [float(r[metric]) for r in groups[label]]
    x = column(a, "run_ms")
    y = column(b, "run_ms")
    assert all(t > 0 for t in x+y)
    changes = [100*(s-t)/s for s,t in zip(x,y)]
    assert abs(median(changes) - float(e["saved_pct"])) < 1e-7
    assert sum(p > 0 for p in changes) == int(e["win"])
    assert abs(median(x) - float(e["reference"])) < 1e-7
    assert abs(median(y) - float(e["candidate"])) < 1e-7
    return dict(device=device, workload=name, baseline=a, candidate=b, blocks=len(x),
                baseline_median_ms=median(x), candidate_median_ms=median(y),
                baseline_peak_median_MiB=median(column(a,"peak_MiB")),
                candidate_peak_median_MiB=median(column(b,"peak_MiB")),
                paired_saving_pct=median(changes), paired_q25_pct=float(e["q25_pct"]),
                paired_q75_pct=float(e["q75_pct"]), wins=int(e["win"]),
                timing_pass=int(e["passes"]), strict_pass=int(e["strict"]),
                observations=int(d["rows"]), distinct_inputs=int(d["distinct_inputs"]),
                text_diff=int(d["text"]), word_time_diff=int(d["times"]),
                baseline_first_order_pct=float(e["ref_first_pct"]),
                candidate_first_order_pct=float(e["cand_first_pct"]))

def effects(device):
    pairs = [
        ("Host", "ak", "Extra encoder handles and revised Swift loop"),
        ("Lookups", "kw", "Token lookup alone in Swift"),
        ("Lookups", "kv", "Position lookup alone in Swift"),
        ("Lookups", "kf", "Both lookups in Swift"),
        ("Lengths", "fm", "Shorter audio context"),
        ("Lengths", "mp", "Also shorten token context"),
        ("Lengths", "py", "Load short function first"),
        ("Lengths", "fy", "Shorter contexts and short function first"),
        ("Buffers", "sp", "Bulk cache copy"),
        ("Buffers", "tp", "Feature reuse"),
        ("Buffers", "up", "Accelerated maximum search"),
        ("Changes", "gp", "Three loop changes together"),
        ("Changes", "jn", "One to two encoder handles"),
        ("Changes", "jp", "One to three encoder handles"),
    ]
    if device == "M5":
        pairs.extend([("Start", "pr", "Resident projections including padding change"),
                      ("Start", "pb", "Resident projections and starting function"),
                      ("Lanes", "71", "Two lanes with resident projections and aligned storage")])
    else:
        pairs.extend([("Resident", "px", "Resident projections on large inputs"),
                      ("Resident", "pr", "Resident projections on all inputs")])
    pairs.extend([("Overlap", "34", "Prepare the next window ahead"),
                  ("Overlap", "35", "Complete alignment separately"),
                  ("Overlap", "32", "Both scheduling changes together")])
    return pairs

def generate(folder):
    headline, components = [], []
    text = [
        "# Nano runtime results on Apple silicon", "",
        "The weights stay the same. We changed the Core ML decoder graphs and Swift code. For a short clip we specialize the attention shapes. For a queue we assign independent windows to separate decoding states. Swift prepares the next window and can align a finished one while decoding continues.", "",
        "If you already have the weight archive, the update downloads 0.82 MB. The two ZIP files total 519.63 MB for a fresh download. The Mac example builds both decoder paths locally. Each has a 76.2 MB decoder weight file with the same SHA-256. These file sizes do not measure peak memory.", "",
        "## A short workload and a long recording", "",
        "The first workload transcribes eight clips totaling 80.22 seconds, one after another. The second uses 33 predefined windows of a 902.945-second English recording assembled from LibriSpeech. Its clock includes input reads and scheduling. Both include word timestamps. The table shows medians of eight warmed runs in seconds. Savings use the median of the eight paired percentages. Peak physical memory is the median of process peaks.", "",
        "| Device | Workload | First release | typealias INT8 | Hybrid | Current | Time saved vs first | Peak MiB, first → current |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for dev,label in DEVICES.items():
        single,batch = ARMS[dev]
        for suite,candidate in (("Single",single),("Long",batch)):
            groups,_,_ = get(folder,dev,suite)
            def seconds(arm):
                if arm not in groups:
                    return "—"
                return f"{median(float(x['run_ms']) for x in groups[arm])/1000:.3f}"
            for a in ("A","B","T"):
                if a in groups:
                    headline.append(summary(folder,dev,suite,a,candidate))
            e = next(d for d in headline if d["device"]==dev and d["workload"]==suite and d["baseline"]=="A")
            assert e["strict_pass"] and e["wins"]==8
            assert e["text_diff"]==e["word_time_diff"]==0
            text.append(f"| {label} | {suite} | {seconds('A')} | {seconds('B')} | {seconds('T')} | {seconds(candidate)} | {e['paired_saving_pct']:.2f}% | {e['baseline_peak_median_MiB']:.1f} → {e['candidate_peak_median_MiB']:.1f} |")
        for suite,candidate in (("Transfer",single),("Scale",batch),("Prefix1s","p"),("Prefix2s","p")):
            headline.append(summary(folder,dev,suite,"A",candidate))
        for suite,pair,description in effects(dev):
            components.append(dict(change=description,**summary(folder,dev,suite,*pair)))
    text += ["",
        "A is the original Whisper Notes conversion. B is the [typealias INT8 implementation](https://huggingface.co/typealias/cohere-transcribe-2.0-nano-CoreML/tree/1ed760071ce095bb9b489db193529571e70d1c67). T keeps its recognizer and changes the host and alignment. The current runtime uses Whisper Notes weights for both profiles. The single and grouped arms are b and 2 on M5, x and 1 on A14. The dash means no scored typealias Long run on this phone. A [separate diagnostic](Parent-comparison/RESULTS.md) observed an iOS memory warning. We make no claim about the missing result.", "",
        "### What changes on first use?", "",
        "Startup can outweigh the speedup. Starting in a new process with system caches available, the median seconds to load and finish the first eight clips were as follows. This excludes app launch, model download and first installation.", "",
        "| Device | First release | Current, single |",
        "| --- | ---: | ---: |"]
    for dev,label in DEVICES.items():
        groups,_,_ = get(folder,dev,"Single")
        def cold(arm):return median(float(x["load_and_warm_ms"]) for x in groups[arm])/1000
        text.append(f"| {label} | {cold('A'):.3f} | {cold(ARMS[dev][0]):.3f} |")
        differences = [r for r in read(folder/"quality"/dev/"differences.csv")
                       if r["reference"]=="A" and r["arm"]==ARMS[dev][0]]
        assert len(differences)==224 and len({r["lang"] for r in differences})==14
        assert all(r["same_text"]==r["same_word_times"]=="1" for r in differences)
        assert sum(int(r["matched_list_words"]) for r in differences)==5322
    text += ["", "### What changed in the output?", "",
        "On each device the single-window path matched the original text and all 5,322 word intervals on 224 held-out FLEURS clips in 14 languages. These comparisons use the original decoder as a reference. They do not establish that the words or their boundaries are correct. See [edits and intervals](WORDS.md) for the other comparisons. Grouping up to six windows on M5 and two on iPhone also preserved text and timing on the 33-window file in all eight repeats. These repeats contain only 33 distinct windows.", "",
        "We also checked two clean builds on the M5. With either profile, the current single and batch modes reproduced all 2,673 word intervals in 33 windows. The optional original decoder with the M5 profile moved one start from 7.00 to 6.99 seconds in both builds. In a separate queue that placed the clip later, the start returned to 7.00 seconds. All words matched. We have not isolated the cause.", "",
        "The separate live prefix experiment omitted word timestamps. The iPhone produced two transient text differences, one per schedule. [Workloads and limits](WORKLOADS.md) describes the differing prefixes, the warm-up policy and thermal exclusions. The [runtime](runtime/) exposes final transcription only.", "",
        "## Component comparisons", "",
        "Each row uses the arms identified in the [component plan](Decoder-study/evaluation/ABLATION.md). Positive percentages mean less elapsed time. A check mark means the timing and output rules both passed, including the win count and both execution orders. A dash records an inconclusive or negative comparison. Each component has its own baseline. The percentages cannot be added. Overlap uses the 33-window long file on Mac and the eight-clip set on iPhone. Lanes uses the long file on Mac. Other component checks use the eight clips.", "",
        "| Change | Contrast | M5 | iPhone 12 mini |",
        "| --- | --- | ---: | ---: |"]
    groups={}
    for row in components:
        key=(row["change"],row["workload"],row["baseline"],row["candidate"])
        cell=f"{row['paired_saving_pct']:+.2f}% ({row['wins']}/8) " + ("✓" if row["strict_pass"] else "–")
        groups.setdefault(key,{})[row["device"]]=cell
    for (name,suite,a,b),cells in groups.items():
        text.append(f"| {name} | {suite} {a} → {b} | {cells.get('M5','n/a')} | {cells.get('A14','n/a')} |")
    text += ["", "## Check the results", "",
        "Run `python3 -ISB runtime_tables.py --check` from this directory. [Head-to-head rows](runtime-results.csv) and [component comparisons](runtime-components.csv) report median process times, the middle half of the paired savings, both orders and output differences. For Transfer, Scale and the prefix workloads the median is over the eight groups, which contain different audio. Prefix1s and Prefix2s compare partial text only. See [all contrasts](Decoder-study/TABLES.md), [startup](START.md), [the protocol](Decoder-study/evaluation/PROTOCOL.md) and [raw measurements](Decoder-study/results/).",""]
    return {"Runtime.md":"\n".join(text),"runtime-results.csv":csv_text(headline),"runtime-components.csv":csv_text(components)}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    opts=parser.parse_args()
    if not __debug__:parser.error("Run without -O")
    here=Path(__file__).resolve().parent
    for key,body in generate(here/"Decoder-study").items():
        path=here/key
        if opts.check:
            assert path.read_bytes()==body.encode(),key
        else:
            with path.open("xb")as f:f.write(body.encode())
        print("Checked" if opts.check else "Created",key)
