"""Recover the Swift source tree from pinned inputs. Does not build, fetch, install, or write to the source folders."""
from pathlib import Path
import sys,json,hashlib,argparse
HERE=Path(__file__).resolve().parent
def digest(raw):return hashlib.sha256(raw).hexdigest()
def once(body,old,new):
    if body.count(old)!=1:raise ValueError("Unexpected entry point")
    return body.replace(old,new)
def assemble(root,study,external,output):
    expected={n:s for s,n in [l.split("  ",1)for l in (root/"source.sha256").read_text().splitlines()]}
    close={}
    def add(path,raw):
        if path in close or path not in expected or digest(raw)!=expected[path]:raise ValueError("Unexpected input "+path)
        close[path]=raw
    for p in sorted((study/"Sources").glob("*.swift")):
        b=p.read_bytes()
        if p.name=="Harness.swift":
            s=once(b.decode(),'let arms = "ABCD','let arms = "UVABCD')
            s=once(s,"static func main() {","static func main() async {")
            b=once(s,"try execute(URL(fileURLWithPath:","try await panelExecute(URL(fileURLWithPath:").encode()
        if p.name=="Phone.swift":
            s=once(b.decode(),"_ completion:(String)->Void) {","_ completion:(String)->Void) async {")
            s=once(s,"try execute(root,arm,suite,0,record)","try await panelExecute(root,arm,suite,0,record)")
            b=once(s,"            runTrial(id,mode,root,file)","            await runTrial(id,mode,root,file)").encode()
        add("src/"+p.name,b)
    add("src/Panel.swift",(root/"bridges/Panel.swift").read_bytes())
    inv=json.loads((root/"adapters.json").read_bytes())
    for tag,spec in inv.items():
        module=spec["module"]
        if tag not in ("U","F","S")or not module.isalpha():raise ValueError("Adapter")
        add(module+"/Bridge.swift",(root/"bridges"/(spec["bridge"]+".swift")).read_bytes())
        for k,h in spec["runtime"].items():
            if Path(k).name!=k or not k.endswith(".swift"):raise ValueError(k)
            b=(external[tag]/k).read_bytes()
            if digest(b)!=h:raise ValueError("Source mismatch "+tag+"/"+k)
            add(module+"/"+k,b)
    if set(close)!=set(expected):raise ValueError("Missing sources")
    output.mkdir()
    for k,v in close.items():
        p=output/k;p.parent.mkdir(exist_ok=True)
        with p.open("xb")as f:f.write(v)
    print("Verified",len(close),"Swift files.")
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("destination",type=Path,help="New folder to create")
    for key in ["U","F","S"]:ap.add_argument("--"+key,type=Path,required=True,help=key+" Swift adapter folder matching adapters.json")
    args=ap.parse_args()
    assemble(HERE,HERE.parent/"Decoder-study",vars(args),args.destination)
