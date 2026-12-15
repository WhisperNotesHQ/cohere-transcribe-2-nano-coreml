"""Descriptive sensitivity checks. Work directly from the paired process tables."""
from pathlib import Path
from statistics import median
import sys,io,csv,json,argparse,math

ROOT=Path(__file__).resolve().parent
def rows(p):
    with p.open(newline="",encoding="utf-8")as f:return list(csv.DictReader(f))
def table(r):
    o=io.StringIO(newline="")
    w=csv.DictWriter(o,fieldnames=list(r[0]),lineterminator="\n")
    w.writeheader();w.writerows(r)
    return o.getvalue()
def sign(x):return (x>0)-(x<0)
def compare(device,name,ref,cand,metric,samples,n,original):
    blocks={}
    for r in samples:
        if r["device"]!=device or r["arm"] not in (ref,cand):continue
        i=int(r["block"])
        pair=blocks.setdefault(i,{})
        assert r["arm"]not in pair
        pair[r["arm"]]=float(r[metric]),int(r["position"])
    assert set(blocks)==set(range(n))
    by_order={True:[],False:[]}
    pct=[]
    for i in range(n):
        (x,a),(y,b)=blocks[i][ref],blocks[i][cand]
        assert x>0 and y>0 and a!=b and all(map(math.isfinite,(x,y)))
        change=100*(x-y)/x
        by_order[a<b].append(change)
        pct.append(change)
    assert len(by_order[True])==len(by_order[False])==n//2
    mean=median(pct)
    assert abs(mean-float(original))<1e-6,(device,name,ref,cand,mean,original)
    wins=sum(v>0 for v in pct)
    lower=[median(pct[:i]+pct[i+1:])for i in range(n)]
    early,late=[median(g) for g in (pct[:n//2],pct[n//2:])]
    a,b=[median(by_order[first]) for first in (True,False)]
    same=lambda values:int(all(sign(t)==sign(mean) and t!=0 for t in values))
    return dict(device=device,study=name,reference=ref,candidate=cand,metric=metric,blocks=n,
        paired_median_pct=mean,wins=wins,losses=sum(v<0 for v in pct),ties=pct.count(0),
        reference_first_pct=a,candidate_first_pct=b,first_half_pct=early,second_half_pct=late,
        omit_one_min_pct=min(lower),omit_one_max_pct=max(lower),order_direction_agrees=same([a,b]),
        halves_direction_agree=same([early,late]),omit_direction_agrees=same(lower),
        raw_pair_min_pct=min(pct),raw_pair_max_pct=max(pct),
        **{f"block_{i:02}_saved_pct":pct[i]if i<n else ""for i in range(12)},
        **{f"omit_block_{i:02}_median_pct":lower[i]if i<n else ""for i in range(12)})
def decoder(source,device,name):
    lookup=json.loads((source/"revealed/key.json").read_bytes())["map"]
    samples=[dict(r,arm=lookup[r["code"]])for r in rows(source/"process.csv")]
    assert all(r["study"]==name and r["device"]==device for r in samples)
    result=[]
    for x in rows(source/"revealed/effects.csv"):
        m=x["metric"]
        if m not in ("peak_MiB","run_ms","load_and_warm_ms","cpu_ms"):continue
        if m=="load_and_warm_ms" and name!="Single":continue
        result.append(compare(device,name,x["a"],x["b"],m,samples,8,x["saved_pct"]))
    return result
def build():
    panel=ROOT/"Six-way"
    rows_panel=rows(panel/"runs.csv")
    allresults=[]
    for p in rows(panel/"paired.csv"):
        if p["candidate"]!="V":continue
        allresults.append(compare(p["device"],"Six-way",p["reference"],"V",p["metric"],rows_panel,12,p["paired_median_saved_pct"]))
    assert len(allresults)==40
    for device in ("M5","A14"):
        for folder in sorted((ROOT/"Decoder-study/results"/device).iterdir()):
            if not folder.is_dir():continue
            allresults.extend(decoder(folder,device,folder.name))
    return allresults
def page(points):
    s=["# How sensitive were the comparisons to run order?","",
       "We rechecked each paired estimate after omitting one complete block at a time. We also split the blocks in two ways, by which implementation ran first and by the earlier and later halves of the schedule. The numbers are percent time saved. A negative number means the candidate took longer.","",
       "These checks were added after the timing protocol was set. They are descriptive and do not replace its criteria. None of the ranges is a confidence interval. Each device is still just one physical unit, and the same clips appear repeatedly.","",
       "## Eight-clip six-way comparison","",
       "The first table uses the 12-block [separate experiment](Six-way/). It compares V2 against each other implementation on the second pass.",""]
    def group(samples):
        s.extend(["| Device | Comparison | Paired | Wins | Reference first | Candidate first | Early / late | Omit one, min to max |",
                  "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"])
        for r in samples:
            label=f"{r['reference']} → {r['candidate']}"
            if r["study"]!="Six-way":label=r["study"]+" "+label
            fmt=lambda k:f"{r[k]:+.1f}%"
            s.append(f"| {r['device']} | {label} | {fmt('paired_median_pct')} | {r['wins']}/{r['blocks']} | {fmt('reference_first_pct')} | {fmt('candidate_first_pct')} | {fmt('first_half_pct')} / {fmt('second_half_pct')} | {fmt('omit_one_min_pct')} to {fmt('omit_one_max_pct')} |")
        s.append("")
    first=[r for r in points if r["study"]=="Six-way"and r["metric"]=="repeat_ms"]
    assert len(first)==10
    group(first)
    s+=["A and V denote Whisper Notes V1 and V2. B is typealias INT8, U is FluidVoice-Labs 8-bit, S is SYMPHONICS and F is the earlier FluidInference q8 model in our v4 adapter.","",
        "## Decoder study","",
        "These are separate eight-block comparisons against the original. Lowercase b and x denote the single-clip candidates. The long-file paths use six lanes on the Mac (2) or two on the phone (1). The lookup rows compare the unmodified graph for this host (k) to token only (w), position only (v) and both (f).",""]
    second=[r for r in points if r["metric"]=="run_ms"and
        ((r["study"]=="Single"and r["reference"]=="A"and r["candidate"]in("b","x"))or
        (r["study"]=="Long"and r["reference"]=="A"and r["candidate"]in("1","2"))or
        (r["study"]=="Lookups"and r["reference"]=="k"and r["candidate"]in("w","v","f")))]
    assert len(second)==10
    group(second)
    flips=[r for r in first+second if min(r[k]for k in ("order_direction_agrees","halves_direction_agree","omit_direction_agrees"))==0]
    s+=["## Reading the ranges","",
        "Each median in the main tables uses all eligible blocks. In the last column, the eight-block study recomputes the median eight times on seven blocks. The twelve-block study uses eleven blocks at a time. A change in sign in either half, run order or omission check calls for caution. Consistent direction alone does not establish a general speed advantage.",""]
    if flips:
        s+=["The following rows above changed direction or reached zero in at least one check.",""]+[f"- {r['device']} {r['study']} {r['reference']} → {r['candidate']}"for r in flips]+[""]
    else:s+=["No row above changed direction in these checks.",""]
    s+=["[All checks](sensitivity.csv) include the individual pairs and the result of each omission, plus separate rows for first use, CPU or memory where measured. Run `python3 -ISB robustness.py --check` in this directory to recompute them from the individual process records.",""]
    return "\n".join(s)
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check",action="store_true")
    args=ap.parse_args()
    if not __debug__:raise ValueError("Keep assertions enabled")
    data=build()
    for k,v in [("SENSITIVITY.md",page(data)),("sensitivity.csv",table(data))]:
        f=ROOT/k
        if args.check:assert f.read_bytes()==v.encode()
        else:
            with f.open("xb")as g:g.write(v.encode())
    print("Recomputed",len(data),"paired estimates and every omitted block.")
