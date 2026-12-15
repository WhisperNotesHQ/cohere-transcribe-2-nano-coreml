"""Cross-check repeated paths against the independent decoder study using per-input hashes."""
from pathlib import Path
import csv,io,json,sys
from collections import defaultdict

HERE=Path(__file__).resolve().parent
def read(p):
    with p.open(newline="",encoding="utf-8") as f:return list(csv.DictReader(f))
def build(root,previous,write=False):
    lines=[]
    scored=read(root/"clips.csv")
    for device,profile in (("M5","b"),("A14","x")):
        d=previous/"results"/device/"Single"
        lookup=json.loads((d/"revealed/key.json").read_bytes())["map"]
        old=read(d/"per-clip.csv")
        for arm,prior in [("A","A"),("V",profile),("B","B")]:
            reference=defaultdict(set)
            for item in old:
                if lookup[item["code"]]==prior:reference[(item["id"],item["pcm"])].add(tuple(item[k]for k in ("text","labels","times")))
            assert len(reference)==8
            rows=[r for r in scored if r["phase"]=="measured" and r["device"]==device and r["arm"]==arm]
            assert len(rows)==96
            counts=[0,0,0,0]
            for r in rows:
                possible=reference[(r["id"],r["sha"])]
                assert possible
                now=tuple(r[k]for k in ("text","labels","times"))
                for i in range(3):counts[i]+=int(all(p[i]!=now[i] for p in possible))
                counts[3]+=int(now not in possible)
            lines.append(dict(device=device,panel=arm,prior_Single=prior,
                   distinct_inputs=len(reference),repeat_rows=len(rows),
                   prior_inputs_with_multiple_outputs=sum(len(s)>1 for s in reference.values()),
                   text_new=counts[0],word_labels_new=counts[1],times_new=counts[2],any_new=counts[3]))
    f=io.StringIO(newline="")
    w=csv.DictWriter(f,fieldnames=list(lines[0]),lineterminator="\n")
    w.writeheader();w.writerows(lines)
    path=root/"continuity.csv"
    if write:
        with path.open("xb")as stream:stream.write(f.getvalue().encode())
    else:assert path.read_bytes()==f.getvalue().encode()
    print(f"Matched audio identifiers on {sum(r['repeat_rows']for r in lines)} repeat calls. New result tuples: {sum(r['any_new']for r in lines)}.")
if __name__=="__main__":
    if not __debug__:raise ValueError("Keep assertions enabled")
    build(HERE,HERE.parent/"Decoder-study")
