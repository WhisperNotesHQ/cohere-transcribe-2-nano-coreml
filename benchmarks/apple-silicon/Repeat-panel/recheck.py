"""Recompute the common-format six-way tables. Python 3.9+, no network or third-party packages."""
from pathlib import Path
import json,sys,statistics,math,csv,io,hashlib,argparse
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import instrument
from design import validate,report,schedule,ARMS,DEVICES,NAMES,sha

here=Path(__file__).resolve().parent
median=statistics.median

def ordered_report(rows):
    """Keep the original left-to-right addition across Python versions.

    Python 3.12 changed float summation. For the eight CPU samples this can
    change the last decimal places of the CSV. Use the same sample order as
    the frozen report, without rounding any input or relaxing byte checks.
    """
    scores = report(rows)
    seconds = 0.0
    for sample in rows[10:18]:
        seconds += sample["cpu"]
    cpu_ms = 1000 * seconds
    assert math.isclose(cpu_ms, scores["repeat_cpu_ms"], rel_tol=2e-15, abs_tol=0)
    scores["repeat_cpu_ms"] = cpu_ms
    return scores
def rows(p):return [json.loads(l)for l in p.read_bytes().splitlines()if l.strip()]
def digest(p):return sha(p.read_bytes())
def read(p):return json.loads(p.read_bytes())
def csvdata(data):
    buf=io.StringIO(newline="")
    out=csv.DictWriter(buf,fieldnames=list(data[0]),lineterminator="\n")
    out.writeheader()
    out.writerows(data)
    return buf.getvalue()
def data(root):
    pin=read(root/"fixed.json")
    assert pin["plan"]==digest(root/"PLAN.md")and pin["design"]==digest(root/"design.py")
    assert pin["parent"]==digest(root/"adapters.json")
    items=pin["input_manifest"]
    assert len(items)==8 and len(set(r["sha256"]for r in items))==8
    assert sum(r["frames"]for r in items)==1283520
    headers=rows(root/"attempts.jsonl")
    observed={}
    for event in rows(root/"events.jsonl"):
        observed.setdefault(event["key"],[]).append(event["row"])
    env={}
    for event in rows(root/"environment.jsonl"):
        ident=(event.pop("index"),event["seq"])
        assert ident not in env
        env[ident]=event
    assert len(headers)==len(set(row["key"]for row in headers))
    assert set(observed)=={row["key"]for row in headers if row["has_receipt"]}
    def steady(r,heat):
        return (r["idle_pct"]is not None and r["pressure_level"]==1 and not r["lowPower"]and
                r["thermal"]==heat and r["swapouts_delta"]==0 and .45<=r["interval_s"]<=1.6)
    scores=[];pairs=[];summaries=[];windows=[];smokes=[]
    for dev in DEVICES:
        sched=schedule(dev)
        assert sched==pin["devices"][dev]["order"]
        assert pin["devices"][dev]["source"]==digest(root/"source.sha256")
        for mode,orders in (("smoke",[ARMS]),("study",sched)):
            for j,order in enumerate(orders):
                group=[r for r in headers if r["device"]==dev and r["phase"]==mode and r["block"]==j]
                assert all(r["arm"]==order[r["position"]] for r in group)
                keep=sorted([v for v in group if v["keep"]],key=lambda q:q["position"])
                assert len(keep)==6 and len({v["attempt"]for v in keep})==1
                assert {r["position"]for r in keep}==set(range(6)) and len({r["thermal"]for r in keep})==1
                assert keep[0]["thermal"]in ([0,1] if dev=="M5"else [0])
                gates=[]
                for r in keep:
                    assert r["success"]and r["reason"]=="ok"and r["exit"]==0 and r["environment"]
                    if dev=="M5":
                        i=r["env"]
                        pre=[env[i,k] for k in range(r["pre_seq"][0],r["pre_seq"][1]+1)]
                        during=[env[i,k] for k in range(r["before_seq"]+1,r["last_seq"]+1)]
                        assert len(pre)==5 and during and all(steady(x,r["thermal"])for x in pre+during)
                        vec=[median(x[k]for x in pre) for k in ("idle_pct","load1","compressed_MiB")]
                        assert vec==r["pre"]and vec[0]>=42 and vec[1]<=10 and min(x["idle_pct"]for x in pre)>=25
                        assert all(all(abs(x-y)<=tol for x,y,tol in zip(vec,old,(8,3,512)))for old in gates)
                        gates.append(vec)
                    raw=observed[r["key"]]
                    assert validate(raw,r["arm"],items,r["thermal"])
                    values=ordered_report(raw)
                    base={k:r[k]for k in ("device","block","attempt","position","arm","thermal","key")}
                    row=dict(base,**values,**instrument.calc(raw),receipt_sha256=r["sha"])
                    if mode=="smoke":
                        smokes.append(row)
                        continue
                    scores.append(row)
                    for x in raw[2:-1]:
                        windows.append(dict(base,**{k:x[k] for k in ("phase","id","lang","sha","frames","text","labels","times","words","empty","missing","ordered","valid","flag")},
                            wall_ms=1000*x["seconds"],cpu_ms=1000*x["cpu"]))
        per={(r["block"],r["arm"]):r for r in scores if r["device"]==dev}
        assert len(per)==72
        a=list(range(12))
        def rep(r):
            return observed[per[r]["key"]][10:18]
        for x in ARMS:
            series=[per[i,x]for i in a]
            med={k:median(r[k]for r in series)for k in ("load_ms","load_first_clip_ms","load_first_pass_ms","first_pass_ms","repeat_ms","repeat_cpu_ms","peak_MiB")}
            vs={k:sum(t[k]!=v[k] for i in a for t,v in zip(rep((i,x)),rep((i,"V"))))
                       for k in ("text","labels","times")}
            summaries.append(dict(device=dev,arm=x,implementation=NAMES[x],blocks=12,**med,
                  repeat_min_ms=min(r["repeat_ms"]for r in series),repeat_max_ms=max(r["repeat_ms"]for r in series),
                  max_peak_MiB=max(r["peak_MiB"]for r in series),
                  flags_first=sum(r["issues_first"]for r in series),flags_repeat=sum(r["issues_repeat"]for r in series),
                  changed_after_warmup=sum(r["changed_after_warmup"]for r in series),
                  repeat_observations=96,**{k+"_diff_vs_V":v for k,v in vs.items()}))
            for y in ARMS:
                if x==y:continue
                for field in ("load_first_clip_ms","load_first_pass_ms","repeat_ms","peak_MiB"):
                    effect=[100*(1-per[i,y][field]/per[i,x][field])for i in a]
                    ref=[effect[i]for i in a if per[i,x]["position"]<per[i,y]["position"]]
                    other=[effect[i]for i in a if per[i,x]["position"]>per[i,y]["position"]]
                    assert len(ref)==len(other)==6
                    pairs.append(dict(device=dev,reference=x,candidate=y,metric=field,
                        paired_median_saved_pct=median(effect),wins=sum(s>0 for s in effect),
                        ref_first_pct=median(ref),cand_first_pct=median(other),min_pct=min(effect),max_pct=max(effect),
                        **{f"block_{i:02}_pct":e for i,e in enumerate(effect)}))
    assert sum(bool(r["keep"])for r in headers)==len(scores)+len(smokes)==156
    assert len(scores)==144 and len(windows)==2304 and len(pairs)==240
    return {"runs.csv":scores,"summary.csv":summaries,"paired.csv":pairs,"clips.csv":windows,"preparation.csv":smokes}
def table(output):
    text=["# Six Core ML implementations, second session","",
          "We repeated the [first session](../Six-way/) with a different balanced order. We ran the same eight recordings in the same order with word timestamps enabled. Each process loaded one implementation, transcribed the 80.22 seconds of audio once, then transcribed them again. The same six paths ran on each device. We kept the early FluidInference v4 conversion in its own adapter, separate from FluidAudio SDK measurements.","",
          "Each timing column gives the median of 12 fresh processes after preparing system caches. The first pass includes model setup. The second pass is the sum of eight repeat calls. A positive paired result means V2 took less time. Peak is the process high-water mark across setup and both passes. Each device represents one physical unit.",""]
    for device in DEVICES:
        text+=["## "+("M5 MacBook Air" if device=="M5" else "iPhone 12 mini"),"",
             "| Implementation | Load + first clip | Load + first pass | Second pass | Peak | V2 time saved on repeat | V2 wins |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for r in output["summary.csv"]:
            if r["device"]!=device:continue
            name=r["implementation"]
            times=" | ".join(f"{r[k]/1000:.3f} s"for k in ("load_first_clip_ms","load_first_pass_ms","repeat_ms"))
            delta="— | —"
            if r["arm"]!="V":
                p,=[p for p in output["paired.csv"]if p["device"]==device and p["metric"]=="repeat_ms"and p["reference"]==r["arm"]and p["candidate"]=="V"]
                delta=f"{p['paired_median_saved_pct']:+.2f}% | {p['wins']}/12"
            text.append(f"| {name} | {times} | {r['peak_MiB']:.1f} MiB | {delta} |")
        here=[q for q in output["summary.csv"]if q["device"]==device]
        a,=[q for q in here if q["arm"]=="A"]
        text+=["",f"V2 and V1 differed on {a['text_diff_vs_V']}/96 repeat texts and {a['times_diff_vs_V']}/96 sets of word intervals. The denominator counts eight clips repeated in twelve blocks. Across all six implementations the checks flagged {sum(q['flags_first']for q in here)} first-pass and {sum(q['flags_repeat']for q in here)} repeat-pass observations. See [per-clip checks](clips.csv) for the flag types.",""]
    text+=["## What can be compared","",
       "This comparison includes the Swift or adapter code around each model. The repeat time includes feature extraction, recognition, text assembly and word timing. Audio reading, result hashing and gaps between items are excluded. System caches were already present. Do not interpret the load columns as first installation or clean compilation.","",
       "Compute the time saved in each matched block before taking the median. A ratio of separate column medians can differ. The [paired data](paired.csv) include each block and both run orders. We make no statistical claim about all hardware, other model revisions, energy use or transcription accuracy. This set has four languages. See the separate [14-language test](../Runtime.md) for changes in text and word timing and the separate long recording for multi-window scheduling.","",
       "## Audit and scope","",
       "Run `python3 -ISB recheck.py` from this directory to regenerate the table and verify each CSV against the events, schedules and environmental samples. This uses the Python standard library. The [protocol](PLAN.md), [version and replay notes](METHOD.md), [pins](fixed.json), [adapter inventory](adapters.json), [attempts](attempts.jsonl), [events](events.jsonl) and [Mac samples](environment.jsonl) document the measurements. [Preparation](preparation.csv) includes just the completed warm-up block for each device and is excluded from the scored tables. The [summary](summary.csv) contains absolute ranges, the [process table](runs.csv) contains all accepted records and the [clip table](clips.csv) contains output hashes, timing and flags.",""]
    return "\n".join(text)
def build(root,write=False):
    output=data(root)
    docs={key:csvdata(rows)for key,rows in output.items()}
    docs["README.md"]=table(output)
    for name,v in docs.items():
        p=root/name
        if write:
            with p.open("xb")as f:f.write(v.encode("utf-8"))
        else:assert p.read_bytes()==v.encode("utf-8"),name
    print("Panel verified. 12 paired blocks per device, 144 scored and 12 preparation processes, 2,304 scored clip calls.")
if __name__=="__main__":
    if not __debug__:raise ValueError("Keep assertions enabled")
    assert len(sys.argv)==1
    build(here)
