"""Rebuild normalized edit distances, error rates and agreement tables from the six-way reference check."""
from pathlib import Path
import argparse, csv, hashlib, io, itertools, json, math, re, sys
from collections import Counter
ROOT=Path(__file__).resolve().parent
STUDY=ROOT.parent/'Decoder-study'
PANEL=ROOT.parent/'Six-way'
sys.path[:0]=[str(ROOT),str(STUDY/'kit')]
from expand_inputs import expand
ARMS='AVBUFS'
def read(path):
    with path.open(newline='',encoding='utf-8')as stream:return list(csv.DictReader(stream))
def text(rows):
    out=io.StringIO(newline='')
    w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def get(path):return json.loads(path.read_bytes())
def edits(a,b):
    # Unit-cost Levenshtein. Independent of the fast implementation used when scoring text.
    costs=list(range(len(b)+1))
    for i,u in enumerate(a,1):
        diag=costs[0]
        costs[0]=i
        for j,v in enumerate(b,1):
            old=costs[j]
            costs[j]=min(costs[j-1]+1,costs[j]+1,diag+int(u!=v))
            diag=old
    return costs[-1]
def audit_events():
    p=get(ROOT/'provenance.json')
    assert p['original_source']==sha(PANEL/'source.sha256')
    assert p['confirm']==sha(STUDY/'sets/confirm.json')
    assert p['comparison']==sha(STUDY/'quality/M5/scores.csv')
    assert p['plan']==sha(ROOT/'PLAN.md')and p['script']==sha(ROOT/'expand_inputs.py')
    assert p['scoring']==sha(ROOT/'reference.py')
    assert p['normalizer']==sha(STUDY/'kit/normalizer.py')
    assert expand((PANEL/'bridges/Panel.swift').read_text())==(ROOT/'Panel.swift').read_text()
    assert p['driver']==sha(ROOT/'Panel.swift')
    log=read(ROOT/'attempts.csv')
    starts=[r for r in log if r['ok']=='True']
    assert len(starts)==48 and len({(r['block'],r['arm'])for r in starts})==48
    assert all(r['ok']=='True' or r['wait_only']=='True' for r in log)
    for r in starts:
        assert r['arm']==p['order'][int(r['block'])][int(r['position'])]
        assert r['heat']in('0','1')and r['pressure']=='1' and r['rc']=='0'
    assert all(sorted(k)==sorted(ARMS)for k in p['order'])
    return len(log)-len(starts)
def checked_scores():
    clips=get(STUDY/'sets/confirm.json')
    corpus={c['id']:c for c in clips}
    assert len(corpus)==len(clips)==224
    assert sorted(Counter(c['lang']for c in clips).values())==[16]*14
    encoded=[json.loads(line)for line in (ROOT/'units.jsonl').read_bytes().splitlines()]
    idx={r['id']:r for r in encoded}
    assert set(idx)==set(corpus) and len(encoded)==224
    scores=read(ROOT/'scores.csv')
    fit={(r['arm'],r['id']):r for r in scores}
    assert len(fit)==len(scores)==1344
    for ident,clip in corpus.items():
        entry=idx[ident]
        assert entry['lang']==clip['lang'] and set(entry)==set(ARMS)|{'id','lang','reference'}
        vocab=set()
        for key in ['reference',*ARMS]:
            for z in entry[key]:
                assert type(z) is int and 0<=z<=len(vocab)
                vocab.add(z)
        for tag in ARMS:
            r=fit[tag,ident]
            assert r['device']=='M5'and r['group']=='holdout224'
            assert r['lang']==clip['lang']and r['pcm']==clip['sha256']and int(r['frames'])==clip['frames']
            assert r['normalized_sha256']==clip['ref']
            assert r['metric']==('CER'if r['lang']in ('zh','ja','ko')else'WER')
            assert len(entry['reference'])==int(r['ref_units'])>0 and len(entry[tag])==int(r['hyp_units'])
            assert edits(entry['reference'],entry[tag])==int(r['edits'])
            for k in ['normalized_sha256','text_sha256','hyp_sha256','labels_sha256','times_sha256']:
                assert re.fullmatch('[0-9a-f]{64}',r[k])
            assert int(r['missing'])==int(int(r['timed_labels'])==0)
        for a,b in itertools.combinations(ARMS,2):
            same=fit[a,ident]['hyp_sha256']==fit[b,ident]['hyp_sha256']
            assert same==(entry[a]==entry[b])
    return scores,fit,corpus
def summarize(scores,fit,corpus):
    precision,agreement,old=[],[],[]
    for arm in ARMS:
        for metric in ['WER','CER']:
            group=[r for r in scores if r['arm']==arm and r['metric']==metric]
            for lang in ['pooled']+sorted(set(r['lang']for r in group)):
                entries=[r for r in group if lang=='pooled'or r['lang']==lang]
                total=lambda k:sum(int(v[k])for v in entries)
                n=total('ref_units')
                changes=total('edits')
                if lang=='pooled':
                    assert (len(entries),n)=={'WER':(176,3991),'CER':(48,2082)}[metric]
                else:assert len(entries)==16
                precision.append(dict(arm=arm,metric=metric,lang=lang,recordings=len(entries),
                    reference_units=n,edits=changes,rate_pct=100*changes/n,
                    **{k:total(k)for k in ['empty','missing','warning','bounds_warning','order_warning']}))
        pairs=[(fit['V',ident],fit[arm,ident])for ident in corpus]
        count=lambda k:sum(u[k]==v[k]for u,v in pairs)
        agreement.append(dict(arm=arm,reference='V',recordings=len(pairs),raw_same=count('text_sha256'),
            normalized_same=count('hyp_sha256'),labels_same=count('labels_sha256'),
            labels_and_times_same=sum((u['labels_sha256'],u['times_sha256'])==(v['labels_sha256'],v['times_sha256'])for u,v in pairs),
            tied_edit_count=count('edits')))
    origin={(r['arm'],r['id']):r for r in read(STUDY/'quality/M5/scores.csv')}
    for arm,prior in [('A','A'),('V','b'),('B','B')]:
        for ident in corpus:
            a,b=origin[prior,ident],fit[arm,ident]
            assert a['pcm']==b['pcm']and a['normalized_sha256']==b['normalized_sha256']
            old.append(dict(arm=arm,earlier=prior,id=ident,raw_same=int(a['text_sha256']==b['text_sha256']),
                normalized_same=int(a['hyp_sha256']==b['hyp_sha256']),edits_same=int(a['edits']==b['edits'])))
    return precision,agreement,old
def intervals(scores,bootstrap):
    names=['V'+tag for tag in ARMS if tag!='V']
    stored=read(ROOT/'paired-errors.csv')if not bootstrap else None
    if bootstrap:
        from paired_errors import paired_errors
        stored=list(paired_errors(scores,names))
    assert len(stored)==10
    for r in stored:
        arm,m=r['arm'],r['metric']
        assert arm!='V'and r['reference']=='V' and r['device']=='M5'and int(r['replicates'])==10000
        data={(v['arm'],v['id']):v for v in scores if v['metric']==m}
        ids=sorted({i for a,i in data})
        d=[int(data[arm,i]['edits'])-int(data['V',i]['edits'])for i in ids]
        assert len(ids)==int(r['clips'])
        assert [sum(v<0 for v in d),sum(v==0 for v in d),sum(v>0 for v in d)]==[int(r[k])for k in ('lower','equal','higher')]
        assert sum(d)==int(r['edit_delta'])
        assert math.isclose(100*sum(d)/sum(int(data[arm,i]['ref_units'])for i in ids),float(r['delta_pp']))
    return stored
def report(stats,agreement,prev,paired,retries):
    names={r['arm']:r['implementation'] for r in read(PANEL/'summary.csv')if r['device']=='M5'}
    counts={(r['arm'],r['metric'],r['lang']):r for r in stats}
    delta={(r['arm'],r['metric']):r for r in paired}
    notes={r['arm']:r for r in agreement}
    out=['# Transcription quality across six Core ML implementations','',
        'We ran each Swift implementation on the same 224 FLEURS recordings on an M5 MacBook Air. The dataset transcripts provide the references. Each language has 16 recordings. We supplied the language and requested word times. This is a separate quality check from the [timing experiment](../Six-way/).','',
        'For 11 languages, we count word edits over 3,991 reference words in 176 recordings. For Chinese, Japanese and Korean, we count character edits over 2,082 characters in 48 recordings. The rates pool reference units within each group. Lower rates mean fewer errors. The last column counts identical unnormalized transcripts against V2, including punctuation.','',
        '| Implementation | Word errors | WER | Character errors | CER | Same text as V2 |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for tag in ARMS:
        w,c=[counts[tag,q,'pooled'] for q in ('WER','CER')]
        same=str(notes[tag]['raw_same'])+'/224' if tag!='V'else'—'
        out.append(f"| {names[tag]} | {w['edits']} | {w['rate_pct']:.2f}% | {c['edits']} | {c['rate_pct']:.2f}% | {same} |")
    out+=['','## How large are the differences?','',
        'Each cell gives the change in percentage points relative to Whisper Notes V2, followed by a 95% paired bootstrap interval. Negative values mean fewer errors for that implementation. We resampled normalized reference sentences within each language 10,000 times. These exploratory intervals have no adjustment for multiple comparisons. A zero-width interval can occur when both systems made the same number of errors on every clip. This does not establish equivalence on other recordings.','',
        '| Implementation | WER change, pp | CER change, pp |','| --- | ---: | ---: |']
    for tag in ARMS:
        if tag=='V':continue
        def val(m):
            r=delta[tag,m]
            x,y,z=[float(r[k]) for k in ('delta_pp','lo_pp','hi_pp')]
            return f'{x:+.3f} [{y:+.3f}, {z:+.3f}]'
        out+=[f'| {names[tag]} | {val("WER")} | {val("CER")} |']
    out+=['','## Per-language results','',
        'With only 16 clips per language a single error can move the displayed rate. This table is for inspecting the errors by language. Avoid using it to rank systems for an entire language.','',
        '| Language | Metric | Units | '+' | '.join(ARMS)+' |','| --- | --- | ---: |'+' ---: |'*6]
    for row in stats:
        if row['arm']!='A'or row['lang']=='pooled':continue
        lang,m=row['lang'],row['metric']
        values=[f"{counts[tag,m,lang]['rate_pct']:.2f}%" for tag in ARMS]
        out.append(f"| {lang} | {m} | {row['reference_units']} | "+' | '.join(values)+' |')
    out+=['',' · '.join(k+' = '+names[k] for k in ARMS),'','## Result checks','',
        f'The 48 completed processes produced 1,344 transcripts. We retained {retries} incomplete process attempts in the [attempt ledger](attempts.csv). All completed results contributed, including any warnings listed here. Each column counts affected recordings. A single recording can appear in multiple columns.','',
        '| System | Empty | No word times | Adapter warning | Invalid word or interval | Non-monotone |','| --- | ---: | ---: | ---: | ---: | ---: |']
    for tag in ARMS:
        hits=[sum(int(counts[tag,m,'pooled'][k]) for m in ['WER','CER']) for k in ('empty','missing','warning','bounds_warning','order_warning')]
        out.append('| '+names[tag]+' | '+' | '.join(map(str,hits))+' |')
    same=sum(x['raw_same']for x in prev)
    out+=['','We check for a nonempty label and a positive, finite interval within the audio with 11 ms end tolerance. The ordering check allows 0.01 ms of overlap. Agreement on a timestamp does not measure its accuracy against a human annotation. Adapter warning definitions are in the [Swift sources](../Six-way/bridges/).','',
        f'For the three systems previously evaluated on the Mac, {same}/672 new outputs exactly matched their own prior text. [Cross-checks](previous.csv) list all comparisons. We confirmed the same input audio and reference digests. These are repeat observations of the same recordings. The iPhone 12 mini has [separate V1 and V2 measurements](../Decoder-study/quality/A14/paired-errors.csv) on these 224 recordings. The six-way quality results here apply only to this Mac.','',
        '## Reproduction','',
        'Read the [protocol](PLAN.md) and the [dataset instructions](../Decoder-study/DATA.md). We used the [same normalizer](../Decoder-study/kit/normalizer.py) for every system. The [reference scorer](reference.py) creates [per-recording counts](scores.csv) and [integer sequences](units.jsonl) without publishing the audio or raw transcripts. Numbers for words and characters restart at each recording. They preserve edit distances. This permits checking the arithmetic independently of model inference. Checking normalization from scratch requires the original reference text and new hypotheses.','',
        'Use `python3 -ISB recalculate.py --check` to recompute edit distances, [pooled and per-language rates](rates.csv), [output matches](matches.csv) and the tables above from the recorded counts and bootstrap file. Run `python3 -IB recalculate.py --check --bootstrap` with NumPy to recompute the [intervals](paired-errors.csv) as well.','',
        'The [Swift driver](Panel.swift) replaces only the outer driver in the [source assembly](../Six-way/prepare_sources.py). It adds a local transcript field, so keep its output private. The encoder, decoder and alignment adapters are unchanged. Supply `corpus0` through `corpus7` to the Mac harness for each arm. See [driver changes](expand_inputs.py) and [provenance](provenance.json).','']
    return '\n'.join(out)

def main():
    if not __debug__:raise ValueError("Enable assertions")
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--check',action='store_true')
    a.add_argument('--bootstrap',action='store_true')
    opts=a.parse_args()
    if not opts.check and not opts.bootstrap:raise ValueError("Use --bootstrap to create the report")
    retries=audit_events()
    samples,fit,corpus=checked_scores()
    prec,agree,old=summarize(samples,fit,corpus)
    comparisons=intervals(samples,opts.bootstrap)
    report_text=report(prec,agree,old,comparisons,retries)
    content={'rates.csv':text(prec),'matches.csv':text(agree),'previous.csv':text(old),'README.md':report_text}
    if opts.bootstrap:content['paired-errors.csv']=text(comparisons)
    for name,body in content.items():
        path=ROOT/name
        if opts.check:
            assert path.read_bytes()==body.encode(),name
        else:
            with path.open('x',encoding='utf-8')as f:f.write(body)
    print("Verified all 1,344 scores, six implementations and 14 languages.")
if __name__=='__main__':main()
