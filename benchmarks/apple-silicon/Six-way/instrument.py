"""Validate the earlier discarded instrumentation run separately."""
import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import design
def calc(ev):
    return {f"after_{i:02}_MiB":ev[i+1]["status"]["footprint"]/1048576 for i in (0,4,8,12,16)}
def initial(root, make_report):
    pin=json.loads((root/"fixed.json").read_bytes())
    old=json.loads((root/"initial.json").read_bytes())
    for k in ("arms","plan","parent","design","materials","input_manifest"):assert old[k]==pin[k],k
    assert pin["amendment"]==design.sha((root/"AMENDMENT.md").read_bytes())
    assert old["devices"]["M5"]["program"]!=pin["devices"]["M5"]["program"]
    for d in design.DEVICES:
        for k in ("order","whitelist"):assert old["devices"][d][k]==pin["devices"][d][k]
    groups={}
    for line in (root/"instrumentation.jsonl").read_text().splitlines():
        r=json.loads(line)
        groups.setdefault((r["phase"],r["block"],r["position"],r["arm"],r["sha"]),[]).append(r["row"])
    assert len(groups)==15
    output=[]
    for (phase,block,position,arm,sha),events in groups.items():
        assert phase in ("smoke","study")
        order=design.ARMS if phase=="smoke" else design.schedule("M5")[block]
        assert order[position]==arm
        assert design.validate(events,arm,pin["input_manifest"],events[0]["status"]["thermal"])
        blob=b"".join((json.dumps(a,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n").encode()for a in events)
        output.append(dict(build="first",device="M5",phase=phase,block=block,position=position,arm=arm,original_sha256=sha,
              canonical_sha256=design.sha(blob),**make_report(events),**calc(events)))
    return output
