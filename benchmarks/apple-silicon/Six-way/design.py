"""Pinned schedules and validation of the common six-implementation measurements."""
from pathlib import Path
import json,math,hashlib
from collections import Counter

ARMS="AVBUFS"
DEVICES=("M5","A14")
NAMES={"A":"Whisper Notes V1","V":"Whisper Notes V2","B":"typealias INT8",
       "U":"FluidVoice-Labs 8-bit","F":"FluidInference v4 (adapter)","S":"SYMPHONICS"}
def sha(b):return hashlib.sha256(b).hexdigest()
def schedule(dev):
    assert dev in DEVICES
    rows=[]
    for i in range(2):
        def order(key,val):
            return sorted(val,key=lambda a:sha(f"WN-panel-27/{dev}/{i}/{key}/{a}".encode()))
        alphabet=order("arm",ARMS)
        for r in order("row","012345"):
            rows.append("".join(alphabet[(j+int(r))%6]for j in (0,1,5,2,4,3)))
    assert len(rows)==12 and all(set(r)==set(ARMS)for r in rows)
    assert all(Counter(q)==Counter(ARMS*2)for q in zip(*rows))
    assert Counter(a+b for q in rows for a,b in zip(q,q[1:]))==Counter({a+b:2 for a in ARMS for b in ARMS if a!=b})
    for a in ARMS:
        for b in ARMS:
            if a!=b:assert sum(q.index(a)<q.index(b) for q in rows)==6
    return rows
def validate(rows,arm,items,t):
    assert len(items)==8 and sum(r["frames"]for r in items)==1283520
    assert [x["phase"] for x in rows]==["begin","load"]+["warm"]*8+["measured"]*8+["complete"]
    assert rows[0]["mode"]=="bench"+arm and rows[0]["tag"]==arm
    for x in rows:
        status=x["status"]
        assert status["thermal"]==t and not status["low"] and status["peak"]>=status["footprint"]>0
        if "seconds"in x:assert math.isfinite(x["seconds"])and 0<x["seconds"]<240
    for x,y in zip(rows[2:-1],items*2):
        assert x["lang"]==y["lang"]and x["sha"]==y["sha256"] and x["id"]==y["id"] and x["frames"]==y["frames"]
        assert all(len(x[j])==64 and int(x[j],16)>0 for j in ("labels","text","times"))
        assert x["cpu"]>=0 and math.isfinite(x["cpu"])and x["words"]>=0
    return True
def report(rows):
    a,b=rows[2:10],rows[10:18]
    ms=lambda xs:sum(x["seconds"]for x in xs)*1000
    bad=lambda x:x["missing"] or x["flag"] or not x["ordered"] or not x["valid"] or x["empty"]
    return dict(load_ms=ms([rows[1]]),load_first_clip_ms=ms(rows[1:3]),load_first_pass_ms=ms(rows[1:10]),
          first_pass_ms=ms(a),repeat_ms=ms(b),repeat_cpu_ms=1000*sum(x["cpu"]for x in b),
          peak_MiB=max(x["status"]["peak"]for x in rows)/1048576,issues_first=sum(bad(x)for x in a),
          issues_repeat=sum(bad(x)for x in b),words=sum(x["words"]for x in b),
          changed_after_warmup=sum(any(x[q]!=y[q]for q in ("text","labels","times"))for x,y in zip(a,b)))
if __name__=="__main__":
    for dev in DEVICES:print(dev,*schedule(dev))
