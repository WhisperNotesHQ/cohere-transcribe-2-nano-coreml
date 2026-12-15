"""Supplementary descriptive checks for the six-way comparison. Uses only Python 3.9+."""
import csv, math, io, argparse
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT=Path(__file__).resolve().parent
PANEL=ROOT/'Six-way'
BLOCKS=range(12)
ARMS='AVBUSF'
def read(name):
    with (PANEL/name).open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))
def csv_text(rows):
    o=io.StringIO(newline='')
    w=csv.DictWriter(o,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return o.getvalue()
def saved(a,b):
    assert min(a,b)>0 and math.isfinite(a+b)
    return 100*(a-b)/a
def close(a,b):
    return math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-8)
def analyze():
    events=read('clips.csv')
    runs=read('runs.csv')
    paired=read('paired.csv')
    assert len(runs)==144 and len(events)==16*len(runs)
    names={r['arm']:r['implementation'] for r in read('summary.csv')}
    found=defaultdict(list)
    for c in events:
        found[c['device'],int(c['block']),c['arm'],c['phase']].append(c)
    tables, details, by_pair=[],[],[]
    order=None
    for device in ('M5','A14'):
        row={(int(r['block']),r['arm']):r for r in runs if r['device']==device}
        assert len(row)==72
        def clips(i,a):
            return found[device,i,a,'measured']
        def wall(i,a,j):
            return float(clips(i,a)[j]['wall_ms'])
        def total(i,a):
            return float(row[i,a]['load_first_pass_ms'])+float(row[i,a]['repeat_ms'])
        for i in BLOCKS:
            for a in ARMS:
                r=row[i,a]
                for phase,metric in [('warm','first_pass_ms'),('measured','repeat_ms')]:
                    z=found[device,i,a,phase]
                    assert len(z)==8 and {x['key']for x in z}=={r['key']}
                    ids=[(x['id'],x['sha'],x['lang'],int(x['frames']))for x in z]
                    if order is None:order=ids
                    assert ids==order and len(set(ids))==8 and sum(x[3]for x in ids)==1283520
                    assert close(sum(float(x['wall_ms'])for x in z),r[metric])
                assert close(float(r['load_ms'])+float(r['first_pass_ms']),r['load_first_pass_ms'])
        for ref in ARMS:
            if ref=='V':continue
            common=dict(device=device,reference=ref,candidate='V',implementation=names[ref])
            all8=[saved(float(row[i,ref]['repeat_ms']),float(row[i,'V']['repeat_ms']))for i in BLOCKS]
            published,=[r for r in paired if r['device']==device and r['reference']==ref and r['candidate']=='V'and r['metric']=='repeat_ms']
            assert close(median(all8),published['paired_median_saved_pct'])
            both=[saved(total(i,ref),total(i,'V'))for i in BLOCKS]
            for i in BLOCKS:
                by_pair.append(dict(**common,block=i,reference_position=row[i,ref]['position'],v2_position=row[i,'V']['position'],
                    reference_both_passes_ms=total(i,ref),v2_both_passes_ms=total(i,'V'),
                    both_passes_saved_pct=both[i],repeat_saved_pct=all8[i]))
            omit=[]
            single=[]
            for j,(key,sha,lang,frames)in enumerate(order):
                before=[wall(i,ref,j)for i in BLOCKS]
                after=[wall(i,'V',j)for i in BLOCKS]
                one=list(map(saved,before,after))
                def subtotal(i,a):
                    return sum(wall(i,a,k)for k in range(8)if k!=j)
                seven=[saved(subtotal(i,ref),subtotal(i,'V'))for i in BLOCKS]
                omit.append(median(seven))
                single.append(median(one))
                values={field+'_equal_pairs':sum(clips(i,ref)[j][field]==clips(i,'V')[j][field]for i in BLOCKS)
                        for field in ('text','labels','times')}
                details.append(dict(**common,clip_number=j+1,id=key,lang=lang,seconds=frames/16000,sha256=sha,
                    ref_ms=median(before),v2_ms=median(after),saved_pct=median(one),
                    faster_blocks=sum(d>0 for d in one),equal_blocks=one.count(0),slower_blocks=sum(d<0 for d in one),
                    without_clip_saved_pct=median(seven),**values,
                    **{f'clip_pct_block_{i:02}':one[i]for i in BLOCKS},
                    **{f'without_clip_pct_block_{i:02}':seven[i]for i in BLOCKS}))
            tables.append(dict(**common,ref_both_ms=median([total(i,ref)for i in BLOCKS]),
                    v2_both_ms=median([total(i,'V')for i in BLOCKS]),both_pct=median(both),
                    both_wins=sum(e>0 for e in both),repeat_pct=median(all8),
                    min_drop=min(omit),max_drop=max(omit),faster_clips=sum(v>0 for v in single)))
    assert (len(details),len(by_pair),len(tables))==(80,120,10)
    return tables,details,by_pair
def report(results):
    lines=['# How much does the choice of recording matter?','',
        'The [main comparison](Six-way/) times the same eight recordings on each device. We used the saved call times for two additional checks. These checks were added after the experiment started. They have no effect on which runs or candidates we kept.','',
        '1. Add model setup, all eight calls and the eight repeat calls in each fresh process. This measures the total time for exactly two passes with existing system caches. It does not predict when another workload will break even.',
        '2. Take out each recording’s repeat call in turn, then compare the sum of the other seven calls within each block. The range below is the smallest and largest of those eight paired medians. We used the calls as recorded. Omitting a call from the sum cannot undo its effect on caches or heat.','',
        'A positive percentage means V2 used less time. We summarize the 12 paired changes against the reference on each row. The second and third columns show separate medians in seconds. The last column counts recordings where V2 had a lower median paired time on the repeat pass. Each clip occurs in a fixed position. Differences between clips can reflect position, content and output length.','']
    for dev,title in [('M5','M5 MacBook Air'),('A14','iPhone 12 mini')]:
        lines+=['## '+title,'',
            '| Reference | Both passes (s) | V2 both (s) | Both saved | Both wins | Repeat saved | Repeat with one clip omitted | Clips faster |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
        for r in results:
            if r['device']==dev:
                lines.append(f"| {r['implementation']} | {r['ref_both_ms']/1000:.3f} | {r['v2_both_ms']/1000:.3f} | {r['both_pct']:+.2f}% | {r['both_wins']}/12 | {r['repeat_pct']:+.2f}% | {r['min_drop']:+.2f}% to {r['max_drop']:+.2f}% | {r['faster_clips']}/8 |")
        lines.append('')
    lines+=['The [per-recording table](per-recording.csv) includes every time change and the counts of exact hash matches across 12 repeat calls for the text, the ordered word labels and the numerical intervals separately. Neither agreement with V2 nor a different count of output words measures accuracy. See the [reference-based evaluation](WORDS.md) for the paths it covers.','',
        'The [two-pass table](two-passes.csv) contains all 120 paired totals. See [run-order and block checks](SENSITIVITY.md) for a different sensitivity test. To reproduce this page and both CSVs, run `python3 -ISB workload_checks.py --check` here.','']
    return '\n'.join(lines)
if __name__=='__main__':
    if not __debug__:raise ValueError('Enable assertions')
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--check',action='store_true')
    options=args.parse_args()
    results,details,pairs=analyze()
    for name,data in [('RECORDINGS.md',report(results)),('per-recording.csv',csv_text(details)),('two-passes.csv',csv_text(pairs))]:
        p=ROOT/name
        if options.check:assert p.read_bytes()==data.encode(),name
        else:
            with p.open('xb')as f:f.write(data.encode())
    print('Recomputed 80 clip comparisons and 120 two-pass pairs.')

