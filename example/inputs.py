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

"""Offline, data-only adapter for the fixed Mac host for our conversion and its original audit."""
import argparse
from collections import defaultdict
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path as P
import re
import struct
import sys
import unicodedata as ud
import wave

HOME=P(__file__).resolve().parent
M = ("D","S","M1","M2","C1","C2")
ENG = ["wn"]
sys.path.insert(0,str(HOME))
sys.dont_write_bytecode=True


def need(ok,msg):
    if not ok:raise ValueError(msg)


def digest(b):return hashlib.sha256(b).hexdigest()


def read_bytes(p,limit=4<<20):
    p=P(p)
    need(p.resolve()==p and p.is_file()and not p.is_symlink() and 0<p.stat().st_size<=limit,"missing, large or linked file")
    return p.read_bytes()


def sha(p):return digest(read_bytes(p))
def read(p):return json.loads(read_bytes(p))
def write(p,b):
    with p.open("xb")as f:f.write(b)
def put(p,obj):write(p,(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())


def csvwrite(p,rows):
    s=io.StringIO();w=csv.DictWriter(s,fieldnames=list(dict.fromkeys(k for x in rows for k in x)),lineterminator="\n")
    w.writeheader();w.writerows(rows);write(p,s.getvalue().encode())


def table(name):
    return list(csv.DictReader(io.StringIO(read_bytes(HOME/"data"/(name+".csv")).decode()),strict=True))


def integrity():
    seen=set()
    for line in read_bytes(HOME/"SHA256SUMS").decode().splitlines():
        h,k=line.split("  ",1)
        need(k not in seen and re.fullmatch(r"[A-Za-z0-9._/-]+",k)and not k.startswith("/")and ".."not in k,"inventory key")
        need(sha(HOME/k)==h,"package checksum")
        seen.add(k)
    need(len(seen)==17 and {"audit.py","inputs.py","data/clips.csv","data/parts.csv","data/requests.csv"}<=seen,"inventory")


def wav(p,frames):
    data=read_bytes(p,2<<20)
    with wave.open(io.BytesIO(data),"rb")as f:
        need((f.getframerate(),f.getsampwidth(),f.getnchannels(),f.getnframes(),f.getcomptype())
             ==(16000,2,1,frames,"NONE"),"expected 16 kHz PCM16 mono of the prescribed length")
        pcm=f.readframes(frames)
        need(len(pcm)==frames*2,"truncated PCM")
    return data,pcm


def wrap(pcm):
    return struct.pack("<4sI4s4sIHHIIHH4sI",b"RIFF",36+len(pcm),b"WAVE",b"fmt ",16,1,1,16000,32000,2,16,b"data",len(pcm))+pcm


def inventory(mode):
    clips={int(x["source_index"]):x for x in table("clips")}
    order=[x for x in table("requests")if x["mode"]==mode]
    need(mode in M and len(order)==dict(zip(M,(6,6,52,52,347,347)))[mode],"request count")
    need(all(int(r["step"])==i for i,r in enumerate(order)),"step order")
    return clips,order


def load_clip(src,i,clip):
    frames=int(clip["frames"])
    if clip["dataset"]=="google/fleurs test":
        raw,pcm=wav(src/"fleurs"/clip["source_key"],frames)
        if digest(raw)!=clip["wav_sha256"]:raw=wrap(pcm)
    else:
        sections=[r for r in table("parts")if int(r["source_index"])==i]
        blocks=[]
        for n,s in enumerate(sections,1):
            need(int(s["part"])==n,"part order")
            _,b=wav(src/"test-clean"/(s["utterance"]+".wav"),int(s["frames"]))
            need(digest(b)==s["pcm_sha256"],"LibriSpeech sample data")
            blocks.append(b)
        pcm=b"".join(blocks)
        raw=wrap(pcm)
    need(len(pcm)==2*frames and digest(raw)==clip["wav_sha256"],"frozen WAV mismatch for "+clip["sample_id"])
    if clip["pcm_sha256"]:need(digest(pcm)==clip["pcm_sha256"],"frozen PCM mismatch")
    return raw,pcm


def arrange(job,mode,src=None):
    clips,order=inventory(mode)
    loaded={}
    out=[]
    for r in order:
        i=int(r["source_index"]);n=int(r["frames"]);role=r["role"]
        clip=clips[i]
        if i not in loaded:
            p=job/"wav"/("source-"+str(i)+".wav")
            if src:
                whole,pcm=load_clip(src,i,clip)
                write(p,whole)
            else:
                whole,pcm=wav(p,int(clip["frames"]))
                need(digest(whole)==clip["wav_sha256"],"stored WAV changed")
            loaded[i]=(p,pcm)
        p,pcm=loaded[i]
        if role=="prefix":
            p=job/"wav"/(r["id"]+".wav")
            need(n%16000==0 and n<int(clip["frames"])-2400,"prefix range")
            prefix=wrap(pcm[:n*2])
            if src:write(p,prefix)
            else:need(read_bytes(p)==prefix,"prefix does not match full source")
        else:need(n==int(clip["frames"]),"full clip length")
        h=sha(p)
        need(not r["archived_wav_sha256"]or h==r["archived_wav_sha256"],"archived input mismatch")
        out.append(dict(id=r["id"],file=str(p),frames=n,lang=r["lang"],sha256=h,dur=n/16000,
                        source_index=-1 if role=="warm"else i))
    return out


def requests(root,code,round_no):
    return arrange(root,code+str(round_no) if code in ("M","C") else code)


def references(mode,provided):
    import audit
    clips,order=inventory(mode)
    required={int(x["source_index"])for x in order if x["role"]=="direct"}
    records=[]
    for i in range(40):
        r=clips[i]
        text=""
        if provided is not None and i in required:
            text=provided[r["sample_id"]]
            sep="" if r["lang"] in ("zh","ja","ko")else " "
            need(isinstance(text,str)and text and digest(sep.join(audit.normalized(text)).encode())==
                 r["normalized_reference_sha256"],"normalized reference mismatch for "+r["sample_id"])
        records.append(dict(id=r["sample_id"],lang=r["lang"],reference=text))
    return records


def prepare(a):
    target=a.job
    need(not target.is_symlink() and not target.exists(),"use a fresh job directory")
    src=a.audio.resolve(strict=True)
    supplied=read(a.references.resolve(strict=True)) if a.references else None
    need(supplied is None or isinstance(supplied,dict),"reference dictionary")
    refs=references(a.mode,supplied)
    target.mkdir(mode=0o700)
    job=target.resolve()
    (job/"wav").mkdir()
    folder=job/"out"/"run";folder.mkdir(parents=True)
    rows=arrange(job,a.mode,src)
    put(job/"queue.json",rows)
    put(job/"references.json",refs)
    put(folder/"plan.json",dict(rows=rows,engine="wn",code=a.mode[0],mode=a.mode,reference=supplied is not None))
    print("Prepared",a.mode,len(rows),"requests. Keep queue, text and logs local.")


def report(a):
    import audit
    job=a.job.resolve(strict=True)
    folder=job/"out"/"run"
    spec=read(folder/"plan.json")
    mode=spec["mode"]
    need(mode in M and type(spec["reference"])is bool,"plan mode")
    rows=arrange(job,mode)
    need(spec["rows"]==rows==read(job/"queue.json") and spec["engine"]=="wn" and spec["code"]==mode[0],"queue")
    refs=read(job/"references.json")
    mapping={x["id"]:x["reference"]for x in refs}if spec["reference"]else None
    need(references(mode,mapping)==refs,"reference identity")
    raw=read_bytes(folder/"result.jsonl",64<<20)
    ev=[json.loads(line)for line in raw.splitlines()]
    need([x["event"]for x in ev]==["start","load"]+["item"]*len(rows)+["done"],"event order")
    need(ev[0]["timestamps"]is True and ev[0]["mode"]=="verbatim" and ev[0]["requests"]==ev[-1]["items"]==len(rows),"completion")
    for x,s in zip(ev[2:-1],rows):
        need(all(x[k]==s[k]for k in ("id","lang","frames","sha256"))and
             x["prompt"]==[13764,7,4,5,221,dict(en=62,zh=50,ja=98,vi=194,ko=110)[s["lang"]]],"request identity")
        need(all(math.isfinite(w[t])for w in x["words"]for t in ("start","end")),"nonfinite word times")
    number=int(mode[1])if len(mode)>1 else 1
    stage={"M":"multi","C":"confirm"}.get(mode[0],"first")
    # Position 0 is a local standalone replay. No historical engine ordering is implied.
    process,clips,steps=audit.inspect(folder,(stage,number,0,"wn",mode[0]))
    need(read_bytes(folder/"result.jsonl",64<<20)==raw,"changed log")
    by_source=defaultdict(dict)
    for x,r in zip(ev[2:-1],steps):
        if r["role"] in ("direct","final"):by_source[r["source"]][r["role"]]=x
        r.pop("text_sha256",None)
    totals=defaultdict(lambda:dict(units=0,direct_edits=0,final_edits=0))
    for c in clips:
        pair=by_source[c["id"]]
        c["direct_final_word_diff"]=int(pair["direct"]["words"]!=pair["final"]["words"])
        if spec["reference"]:
            t=totals[c["lang"]]
            for k in t:t[k]+=c[k]
        else:
            for k in ("direct_edits","final_edits","last_edits","units"):c.pop(k)
    for k in ("direct_edits","final_edits","units"):process.pop(k)
    for lang,t in totals.items():
        t["metric"]="CER"if lang in ("zh","ja","ko")else "WER"
        t["direct_pct"]=100*t["direct_edits"]/t["units"]
        t["final_pct"]=100*t["final_edits"]/t["units"]
    process.update(mode=mode,reference=spec["reference"],by_language=totals,peak_thermal=max(x["metrics"]["thermal"]for x in ev))
    out=job/"report"
    out.mkdir()
    put(out/"process.json",process)
    csvwrite(out/"clips.csv",clips);csvwrite(out/"steps.csv",steps)
    print("Checked",mode,len(rows),"requests.",len(clips),"clips. Scored references:",spec["reference"])


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("check")
    prepare_cli=sub.add_parser("prepare")
    prepare_cli.add_argument("--mode",choices=M,required=True)
    prepare_cli.add_argument("--audio",type=P,required=True)
    prepare_cli.add_argument("--references",type=P)
    prepare_cli.add_argument("--job",type=P,required=True)
    sub.add_parser("audit").add_argument("--job",type=P,required=True)
    a=p.parse_args()
    integrity()
    if a.action=="check":
        for mode in M:
            clips,order=inventory(mode)
            print(mode,len(order),"requests,",sum(r["role"]=="prefix"for r in order),"prefixes")
    elif a.action=="prepare":prepare(a)
    else:report(a)


if __name__=="__main__":
    try:main()
    except ValueError as e:
        sys.exit("STOP "+str(e))
