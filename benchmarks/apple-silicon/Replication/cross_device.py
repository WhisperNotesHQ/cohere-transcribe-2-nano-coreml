"""Post-hoc check of word intervals on a single Mac and a single iPhone."""
from pathlib import Path
from collections import Counter
import hashlib, csv, io, json, math, sys
HERE=Path(__file__).resolve().parent
DEVICES=('M5','A14')
def require(test,*args):
    if not test:raise ValueError('Interval check failed',*args)
def sha(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def collect(d,dev):
    m=json.loads((d/'revealed/key.json').read_bytes())['map']
    want=['A','b' if dev=='M5' else 'x']
    results={a:{} for a in want}
    with (d/'per-clip.csv').open(newline='',encoding='utf-8') as f:
        for obj in csv.DictReader(f):
            arm=m[obj['code']]
            if arm not in want:continue
            name=obj['id']
            require(name not in results[arm] and obj['device']==dev and obj['study']=='Transfer',d,name)
            fields=('lang','frames','pcm','text','labels','tokens','ids','words','times','ctc')
            require(all(obj[k] and len(obj[k])==64 for k in ('text','labels','pcm','ids','times','ctc')),name)
            results[arm][name]={k:obj[k]for k in fields}
    baseline=results['A']
    require(len(baseline)==224 and len(set(r['pcm']for r in baseline.values()))==224,d)
    lang=Counter(r['lang']for r in baseline.values())
    require(len(lang)==14 and set(lang.values())=={16},d)
    require(results[want[1]]==baseline,d,'V1 vs V2')
    return baseline
def number(t):
    n=round(1000*t)
    require(math.isfinite(t) and 0<=t and abs(1000*t-n)<1e-6,t)
    return n
def render(studies,anchors):
    records={}
    for d in studies:
        for dev in DEVICES:
            r=collect(d[dev],dev)
            require(r==records.setdefault(dev,r),dev,'two sessions')
    require(len(studies)==2,'sessions')
    mac,phone=[records[k] for k in DEVICES]
    require(set(mac)==set(phone),'inputs')
    changed=set()
    differences=[]
    for name in sorted(mac):
        a=mac[name]
        b=phone[name]
        require(all(a[k]==b[k] for k in ('lang','pcm','frames','text','labels','ids','tokens','words')),name)
        if not any(a[k]!=b[k] for k in ('times','ctc')):continue
        changed.add(name)
        require(name in anchors,'missing clip',name)
        for field in ('times','ctc'):
            x,y=[anchors[name][dev][field]for dev in DEVICES]
            require(sha(x)==a[field] and sha(y)==b[field],field,name,'array digest')
            require(len(x)==len(y)==int(a['words']),field,name,'length')
            for j,(left,right) in enumerate(zip(x,y)):
                ms,me,ps,pe=map(number,left+right)
                require(ms<=me and ps<=pe,name,j)
                if left==right:continue
                maximum=max(abs(ms-ps),abs(me-pe))
                require(maximum>0,name,j)
                differences.append(dict(clip=name,language=a['lang'],stage=field,word_index=j,
                         mac_start_ms=ms,mac_end_ms=me,phone_start_ms=ps,phone_end_ms=pe,
                         max_delta_ms=maximum))
    require(set(anchors)==changed,'array inventory')
    buffer=io.StringIO()
    writer=csv.DictWriter(buffer,fieldnames=list(differences[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(differences)
    word_count=sum(int(r['words'])for r in mac.values())
    n=Counter(x['max_delta_ms']for x in differences if x['stage']=='times')
    aux=Counter(x['max_delta_ms']for x in differences if x['stage']=='ctc')
    require(word_count==5322 and n=={10:10,30:1,130:1} and aux=={80:3},word_count,n,aux)
    require(len(set(x['clip']for x in differences if x['stage']=='times'))==12,'clips')
    require(len(set(x['clip']for x in differences if x['stage']=='ctc'))==2,'CTC clips')
    md="""# Do Mac and iPhone return the same word times?

We compared the same 224 FLEURS recordings on one M5 MacBook Air and one iPhone 12 mini. This post-hoc check uses the single-window path, known languages and two schedules on the same inputs. Each of 14 languages contributes 16 recordings.

| Comparison | Identical transcripts | Identical final word intervals |
| --- | ---: | ---: |
| M5, V1 vs V2 in each session | 224/224 | 5,322/5,322 |
| iPhone, V1 vs V2 in each session | 224/224 | 5,322/5,322 |
| Same device, session 1 vs 2 for either version | 224/224 | 5,322/5,322 |
| Mac vs iPhone, either version in either session | 224/224 | 5,310/5,322 |

The same 12 intervals differed across devices in both versions and both sessions. Each was in a different clip. We compared the start and end of each word and used the larger absolute difference, counting a word only once. Ten differed by 10 ms, one by 30 ms and one by 130 ms. For the largest difference (Italian, `confirm04it`, word index 33), both starts were 25.34 s. The end was 26.08 s on Mac and 25.95 s on iPhone.

The intermediate CTC arrays differed in three intervals from two other clips, by 80 ms each. These are separate from the final word times. No human word-boundary annotations were used. This check measures agreement. It cannot establish which boundary was closer to speech or identify the hardware or software component responsible.

## Audit

Run `python3 -ISB cross_device.py --check` from this folder with the sibling Decoder-study folder in place. The command uses only the standard library. It compares input digests, frame counts, language codes, full transcript digests, token sequences, word labels, counts and both interval digests in the first and second sets of per-clip files. Only V1 (A) and V2 single (b on Mac, x on iPhone) are included.

* [Every difference](boundary-deltas.csv) gives zero-based word indices and times in milliseconds. The `times` rows are final word intervals. The `ctc` rows refer to the intermediate alignment.
* [Timing arrays for clips with differences](intervals.json) contain complete numeric arrays in seconds for those clips, without text or audio. Each array is checked against its digest in both sessions for both versions.
* The first session used the [Mac](../Decoder-study/results/M5/Transfer/per-clip.csv) and [phone](../Decoder-study/results/A14/Transfer/per-clip.csv) transfer sets. The second used the [Mac](results/M5/Transfer/per-clip.csv) and [phone](results/A14/Transfer/per-clip.csv) sets here.
"""
    return {'CROSS-DEVICE.md':md,'boundary-deltas.csv':buffer.getvalue()}
def run():
    require(sys.argv[1:]in ([],['--check']),'arguments')
    studies=[{dev:folder/'results'/dev/'Transfer' for dev in DEVICES}for folder in (HERE.parent/'Decoder-study',HERE)]
    for file,content in render(studies,json.loads((HERE/'intervals.json').read_bytes())).items():
        p=HERE/file
        if len(sys.argv)==1 and not p.exists():p.write_bytes(content.encode())
        require(p.read_bytes()==content.encode(),file)
    print('Cross-device intervals verified for 224 recordings and 5,322 words, each version and session.')
if __name__=='__main__':run()
