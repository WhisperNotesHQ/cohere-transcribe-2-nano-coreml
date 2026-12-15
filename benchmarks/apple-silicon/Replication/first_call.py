"""Recompute the post hoc decoder preload check on the same short first recording."""
from pathlib import Path
from statistics import median
from math import isclose,isfinite
import argparse,json,csv,io
ROOT=Path(__file__).resolve().parent
METRICS=['load_ms','first_ms','start_ms','load_and_warm_ms','run_ms']
def read(path):
    with path.open(newline='',encoding='utf-8')as stream:return list(csv.DictReader(stream))
def table(data):
    o=io.StringIO(newline='')
    w=csv.DictWriter(o,fieldnames=list(data[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(data)
    return o.getvalue()
def load(group,device,name,ab,functions):
    control=ROOT/'controls'/device/('design.json'if device=='M5'else'before-design.json')
    config=json.loads(control.read_bytes())['configs']
    a,b=[dict(config[x])for x in ab]
    assert (a.pop('decoder'),b.pop('decoder'))==functions and a==b
    study=group/'results'/device/name
    key=json.loads((study/'revealed/key.json').read_bytes())['map']
    p=read(study/'process.csv')
    assert len(p)==32 and len(set(key.values()))==4
    data={(key[r['code']],int(r['block'])):r for r in p}
    assert len(data)==32
    c=read(study/'per-clip.csv')
    assert len(c)==32*8
    for row in p:
        assert int(row['n'])==8 and row['device']==device and row['study']==name
        assert isclose(float(row['start_ms']),float(row['load_ms'])+float(row['first_ms']),abs_tol=1.e-6)
        assert isclose(float(row['load_and_warm_ms']),float(row['load_ms'])+float(row['warmup_ms']),abs_tol=1.e-6)
        clips=[x for x in c if x['code']==row['code'] and x['block']==row['block']]
        assert len(clips)==8 and clips[0]['id']=='en_us/0003' and int(clips[0]['frames'])==70080
        assert clips[0]['pcm']=='f126a772339513dd286b569c9cfd7ac2ceb827d1bd74c2cb55f7aa177f0e350a'
    return data
def compute():
    pairs,est=[],[]
    for device,study,ab,functions in [
            ('M5','Lengths','py',('fresh','tiny')),('M5','Start','py',('fresh','tiny')),
            ('A14','Lengths','py',('fresh','tiny')),('A14','Resident','py',('fresh','tiny')),
            ('M5','Start','rb',('crossLarge','crossSmall'))]:
        for session,group in enumerate([ROOT.parent/'Decoder-study',ROOT],1):
            runs=load(group,device,study,ab,functions)
            shared=dict(device=device,study=study,reference=ab[0],candidate=ab[1],session=session)
            for metric in METRICS:
                result=[]
                for i in range(8):
                    x,y=[runs[tag,i]for tag in ab]
                    v,w=[float(r[metric])for r in (x,y)]
                    assert all(isfinite(z) and z>0 for z in (v,w))
                    order=int(x['position'])<int(y['position'])
                    r=dict(**shared,metric=metric,block=i,reference_first=int(order),
                           reference_ms=v,candidate_ms=w,saved_ms=v-w,saved_pct=100*(1-w/v))
                    pairs.append(r)
                    result.append(r)
                middle=lambda k:median(r[k]for r in result)
                order_effect=lambda j:median(r['saved_pct']for r in result if r['reference_first']==j)
                omitted=[median(r['saved_pct']for r in result if r['block']!=i)for i in range(8)]
                est.append(dict(**shared,metric=metric,reference_ms=middle('reference_ms'),candidate_ms=middle('candidate_ms'),
                    paired_ms=middle('saved_ms'),saved_pct=middle('saved_pct'),wins=sum(r['saved_ms']>0 for r in result),
                    reference_first_pct=order_effect(1),candidate_first_pct=order_effect(0),
                    leave_one_out_low_pct=min(omitted),leave_one_out_high_pct=max(omitted)))
    assert len(pairs)==400 and len(est)==50
    return pairs,est
def page(est):
    lines=['# Which decoder function loads first?','',
        'This follow-up separates the cost of loading a function from the cost of using it. We added the analysis after seeing a reversal in the warmed Mac timings. It uses existing trials and keeps both schedules.','',
        'Every process starts with the same 4.38 s English recording (`en_us/0003`). The benchmark loads one decoder function in advance and loads others when needed. The initial function changes within each pair. The rule that selects a function for each utterance stays the same. See [Forward.swift](../Decoder-study/Sources/Forward.swift) and the [configuration records](controls/).','',
        '* **p → y** uses the experimental selector on both devices. The initial function changes from `fresh` to `tiny`. We include every bench group containing this pair. In each session the Lengths group runs it alongside f and m. The Mac Start group runs it alongside r and b. The phone Resident group runs it alongside x and r. These groups share the same first recording. We report them separately.',
        '* **r → b** uses the resident decoder on the Mac. The initial function changes from `crossLarge` to `crossSmall`. The Mac single-file example uses `b`. The phone example uses a separate profile, `x`.','',
        '## Paired time saved','',
        'Each cell gives the median of eight paired percentage changes and the number of blocks in which the second version finished sooner. Positive values mean less time. A minus sign means more time.','',
        '| Device, group and pair | Session | Load alone | First call alone | Load + first clip | Load + eight clips | Warm eight clips |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for i in range(0,len(est),len(METRICS)):
        series=est[i:i+len(METRICS)]
        item=series[0]
        dev='M5 MacBook Air' if item['device']=='M5' else 'iPhone 12 mini'
        name=dev+' · '+item['study']+' · '+item['reference']+' → '+item['candidate']
        numbers=[f"{r['saved_pct']:+.1f}% ({r['wins']}/8)"for r in series]
        lines+=['| '+' | '.join([name,str(item['session'])]+numbers)+' |']
    lines+=['','## Reading the clocks','',
        'The first call includes the complete transcript and word times for the first recording. The load plus first clip column adds the measured model load and first transcription for each process before pairing. The first pass includes the first clip. The warm pass repeats the same eight recordings. The columns overlap. Adding their percentages would double-count work.','',
        'Preloading the function used by the first short recording can avoid loading a second function immediately. Longer first recordings can take a different path. This test covers one fixed first recording on the same two physical units, with system caches available. It excludes download, installation, process launch, microphone capture and UI time. It cannot predict the time to the first live subtitle.','',
        'Read [the paired observations](preload-pairs.csv) and [the estimates](preload-estimates.csv) for milliseconds, execution-order splits and leave-one-block-out checks. Each session pairs the two configurations within its own blocks. Run `python3 -ISB first_call.py --check` to recompute all 50 estimates.','']
    return '\n'.join(lines)
if __name__=='__main__':
    if not __debug__:raise ValueError('Enable assertions')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check',action='store_true')
    params=p.parse_args()
    pairs,est=compute()
    for name,value in [('PRELOAD.md',page(est)),('preload-pairs.csv',table(pairs)),('preload-estimates.csv',table(est))]:
        path=ROOT/name
        if params.check:assert path.read_bytes()==value.encode(),name
        else:
            with path.open('xb')as f:f.write(value.encode())
    print('Recomputed',len(est),'preload estimates on two devices.')
