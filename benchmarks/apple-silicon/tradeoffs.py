"""Compare measured time, output and peak physical memory within each workload."""
import argparse, csv, json, math
from pathlib import Path
from statistics import median

def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))

def plan(device):
    single = 'b' if device == 'M5' else 'x'
    runs = [('Single', 'ABT' + single), ('Transfer', 'ABT' + single if device == 'M5' else 'Ax')]
    if device == 'M5':
        runs.append(('Short', 'ABTb'))
    runs.extend([('Long', 'ABT2' if device == 'M5' else 'ATx1'),
                 ('Scale', 'Ab12' if device == 'M5' else 'A1'), ('Prefix1s','Ap'), ('Prefix2s','Ap')])
    return runs

def rows(path, device, study, expected):
    key = json.loads((path/'revealed/key.json').read_bytes())
    mapping = key['map']
    assert key['raw'] == expected and set(mapping.values()) == set(expected)
    procs, clips = {}, {}
    for p in read(path/'process.csv'):
        assert (p['device'], p['study']) == (device, study)
        k = (int(p['block']), mapping[p['code']])
        assert k not in procs
        procs[k] = p
        clips[k] = []
    assert set(procs) == {(i,a) for i in range(8) for a in expected}
    for c in read(path/'per-clip.csv'):
        k = (int(c['block']), mapping[c['code']])
        assert (c['device'], c['study']) == (device, study)
        clips[k].append(c)
    def index(k):
        audio = [(c['id'],c['pcm'],c['lang'],int(c['frames'])) for c in clips[k]]
        assert len(audio)==int(procs[k]['n']) and len(set(audio))==len(audio)
        return sorted(audio)
    def values(a, field):
        v = [float(procs[i,a][field]) for i in range(8)]
        assert all(math.isfinite(q) and q>0 for q in v)
        return v
    declared = {q['b']:q for q in read(path/'revealed/effects.csv') if q['a']=='A' and q['metric']=='run_ms'}
    checks = {q['b']:q for q in read(path/'revealed/differences.csv') if q['a']=='A'}
    totals = {q['code']:q for q in read(path/'revealed/totals.csv')}
    reference = values('A','run_ms')
    fixed = study in ('Single','Long','Short')
    if fixed:
        assert all(index((i,'A')) == index((0,'A')) for i in range(1,8))
    for arm in expected:
        assert all(index((i,arm)) == index((i,'A')) for i in range(8))
        peak = values(arm,'peak_MiB')
        time = values(arm,'run_ms')
        n = sum(len(clips[i,arm]) for i in range(8))
        assert n == int(totals[arm]['rows'])
        for field, vs in [('peak_MiB',peak),('run_ms',time)]:
            assert math.isclose(median(vs),float(totals[arm][field]))
        observed = median(time) if fixed else sum(time)
        saving = wins = agreement = '—'
        if arm != 'A':
            effects = [(a-b)*100/a for a,b in zip(reference,time)]
            effect = median(effects)
            q = declared[arm]
            same = checks[arm]
            win = sum(e>0 for e in effects)
            assert math.isclose(effect,float(q['saved_pct']),abs_tol=1e-8) and win==int(q['win'])
            assert int(same['rows']) == n
            left = int(same['text'])
            right = int(same['times'])
            assert 0<=left<=n and 0<=right<=n
            agreement = f'{left:,}' if study in ('Prefix1s','Prefix2s') else f'{left:,} / {right:,}'
            saving = f'{effect:+.1f}%'
            wins = f'{win}/8'
        yield [study,arm,f'{n:,}',f'{observed/1000:.3f}',saving,wins,
               f'{median(peak):.1f} / {max(peak):.1f}',agreement]

def sensitivity(path, reference, candidate):
    mapping = json.loads((path/'revealed/key.json').read_bytes())['map']
    proc = read(path/'process.csv')
    pairs = {(int(x['block']),mapping[x['code']]):float(x['run_ms']) for x in proc}
    d = [100 * (1 - pairs[i,candidate] / pairs[i,reference]) for i in range(8)]
    restricted = [median(d[:i]+d[i+1:]) for i in range(8)]
    return [f'{median(d):+.1f}%',f'{min(restricted):+.1f}% to {max(restricted):+.1f}%']

def previews(path,device,study):
    """Compare each observation at the same audio length. Later agreement does not imply correctness."""
    mapping = json.loads((path/'revealed/key.json').read_bytes())['map']
    assert set(mapping.values()) == {'A','p'}
    clips={}
    for row in read(path/'per-clip.csv'):
        assert (row['device'],row['study']) == (device,study)
        clip=(row['id'],row['pcm'],row['lang'])
        length=int(row['frames'])
        label=mapping[row['code']]
        group=clips.setdefault(clip,{}).setdefault(length,{})
        assert label not in group
        group[label]=row
    assert len(clips)==224
    changed, last, next_match, comparisons = 0,0,0,0
    remarks=[]
    calls={'A':[], 'p':[]}
    for (_,_,lang),lengths in sorted(clips.items()):
        times=sorted(lengths)
        for i,length in enumerate(times):
            pair=lengths[length]
            assert pair.keys()=={'A','p'} and pair['A']['block']==pair['p']['block']
            comparisons+=1
            for flag in calls:
                value=float(pair[flag]['latency_ms'])
                assert value>0 and math.isfinite(value)
                calls[flag].append(value)
            if pair['A']['text']==pair['p']['text']:
                continue
            changed+=1
            if i+1==len(times):
                last+=1
            else:
                after=lengths[times[i+1]]
                next_match+=int(after['A']['text']==after['p']['text'])
            if device=='A14' and study=='Prefix1s':
                assert lang=='el' and length==48000 and times[i+1:]==[64000,80000,96000]
                assert all(lengths[t]['A']['text']==lengths[t]['p']['text'] for t in times if t!=length)
                remarks.append('On the 12 mini, one Greek preview in Prefix1s differed at three seconds and matched again at four, five and six seconds.')
            elif device=='A14' and study=='Prefix2s':
                assert lang=='de' and length==128000 and times[i+1:]==[160000,192000,224000]
                assert all(lengths[t]['A']['text']==lengths[t]['p']['text'] for t in times if t!=length)
                remarks.append('One German preview in Prefix2s differed at eight seconds and matched again at ten, twelve and fourteen seconds.')
    check,=[v for v in read(path/'revealed/differences.csv') if v['a']=='A' and v['b']=='p']
    assert comparisons==int(check['rows']) and changed==int(check['text'])
    def summary(items):
        sorted_values=sorted(items)
        return ' / '.join(f'{x:,.1f}' for x in (median(items),sorted_values[math.ceil(.95*len(items))-1],max(items)))
    return ' | '.join([{'M5':'Mac','A14':'12 mini'}[device], study,
        f'{comparisons:,}',str(changed),str(next_match),str(last),summary(calls['A']),summary(calls['p'])]),remarks

def preview_report(folder):
    out=['','## How often did preview text differ?','',
     'Prefix1s replays the start of an utterance every second up to six seconds. Prefix2s does this every two seconds up to 14 seconds. Each interval starts from the same point in the clip. A remaining half second or more adds a final update within the limit. Each row covers 224 recordings. The names describe timing patterns on both devices. These runs use saved speech and measure partial text without word alignment. They exclude capture, keyboard work and screen drawing.', '',
     'We compare the original and revised text for each update. The next two counts refer only to updates where the text differed. A difference at the last tested length has no following observation. The timing columns give the median, nearest-rank 95th percentile and maximum for individual calls in milliseconds. All measured updates count, including the first use of a longer input.', '',
     'Device | Pattern | Updates | Text differed | Matched at next update | Differed at last update | Original (ms) | Revised (ms)',
     '--- | --- | ---: | ---: | ---: | ---: | ---: | ---:']
    notes=[]
    for device in ['M5','A14']:
        for name in ['Prefix1s','Prefix2s']:
            row,remarks=previews(folder/'results'/device/name,device,name)
            out.append(row)
            notes.extend(remarks)
    assert len(notes)==2
    out.extend(['',' '.join(notes)+' Both systems can change their wording as more speech arrives. Agreement here says nothing about which text is closer to the recording.'])
    return out


def cooling(folder):
    lines=['','## What the phone timing excludes','',
       'The iPhone had to report a nominal thermal state throughout each measured run. A heat interruption stopped the attempt. After cooling, the phone repeated the entire block in the same order. If one arm had already finished, its time from the interrupted block was also excluded. We call these completed but unpaired runs below. These measurements do not describe sustained use on a warm phone or battery life.', '',
       'Study | Total launches | Scored | Stopped by thermal check | Completed but unpaired | Stopped arm (count)',
       '--- | ---: | ---: | ---: | ---: | ---']
    for study,arms in plan('A14'):
        link='results/A14/'+study+'/attempts.csv'
        rows=read(folder/link)
        groups={}
        scores=set()
        held=0
        interrupted={x:0 for x in arms}
        for r in rows:
            k=(int(r['block']),int(r['attempt']))
            groups.setdefault(k,[]).append(r)
        for (block,trial),batch in groups.items():
            batch.sort(key=lambda r:int(r['position']))
            assert [int(r['position']) for r in batch]==list(range(len(batch)))
            assert all(r['outcome']=='complete' for r in batch[:-1])
            if batch[-1]['outcome']=='complete':
                assert {r['arm'] for r in batch}==set(arms) and len(batch)==len(arms)
                assert all(r['measured']=='1' and r['final_thermal']=='0' for r in batch)
                assert block not in scores
                scores.add(block)
            else:
                assert batch[-1]['outcome']=='thermal'
                assert all(r['measured']=='0' for r in batch)
                assert any(b==block and later>trial and [r['arm'] for r in sorted(pair,key=lambda r:int(r['position']))][:len(batch)]==[r['arm'] for r in batch] for (b,later),pair in groups.items())
                held+=len(batch)-1
                interrupted[batch[-1]['arm']]+=1
        scored=8*len(arms)
        assert scores==set(range(8)) and len(rows)==scored+held+sum(interrupted.values())
        desc=', '.join(f'{arm} ({n})' for arm,n in interrupted.items() if n) or '—'
        lines.append(f'[{study}](Decoder-study/{link}) | {len(rows)} | {scored} | {sum(interrupted.values())} | {held} | {desc}')
    lines.extend(['','A thermal check can fail before an arm has done much work. The phone still reflects the preceding launches, so these counts do not identify which decoder generated the heat. The [full study](Decoder-study/TABLES.md) also lists excluded attempts for the component tests.'])
    return lines


def document(folder):
    body = ['# How the workload changes the result', '',
        'We compared the public Whisper Notes implementation (A), typealias INT8 (B), the hybrid (T) and the new Whisper Notes decoders. The hybrid uses the typealias recognizer with changes to Swift and word timing. The new decoders use the original Whisper Notes weights.', '',
        'Read across each group of rows. Each comparison uses the same device, set of inputs and word timing setting. A missing arm means we did not run that comparison. We limited the phone studies after the earlier memory checks. The [first study](Parent-comparison/RESULTS.md) includes the separate short-clip comparison on the phone.', '',
        '* **Time** covers the timed work after warm-up. Single, Short and Long repeat fixed inputs and show the median seconds per pass. Transfer, Scale, Prefix1s and Prefix2s vary the inputs and show total seconds over all eight blocks. Compare systems in the same study only.',
        '* **Saving** is the median of eight paired percentages relative to A. Each block gets the same weight. Wins count blocks with a shorter time. Negative savings mean that implementation took longer.',
        '* **Peak MiB** shows the median and maximum process high-water mark across the eight accepted runs. The [startup results](START.md) and the [interruptions](Decoder-study/TAILS.md) are reported separately.',
        '* **Differences** counts observations with different text and observations with different timestamped word output relative to A. The two counts can overlap. Identical text can contain the same error. See the [word-level analysis](WORDS.md) and the [ground-truth comparison](Decoder-study/quality/M5/paired-errors.csv).', '',
        '### Workloads', '',
        'Single transcribes eight clips in sequence. Transfer uses 224 additional clips in 14 languages. Short uses 66 clips of 2–6 seconds. Long transcribes 33 fixed windows from one 902.945-second English recording. Scale uses the Transfer audio in batches. Repeated passes count as observations of the same audio.', '',
        'Prefix1s and Prefix2s replay the partial audio available at each update. They measure compute time for the preview text. They omit word timing, microphone capture, waiting for speech and display time. Their last column counts text changes only.', '',
        'The new single-window decoders are **b** on Mac, **x** on iPhone and **p** for previews. **1** and **2** process groups of two and six independent windows respectively. The [full tables](Decoder-study/TABLES.md) also include the memory-intensive capacity test and the controls for individual changes.']
    for device,title in [('M5','M5 MacBook Air'),('A14','iPhone 12 mini')]:
        body.extend(['','## '+title,'','Study | Arm | Observations | Time (s) | Saving | Wins | Peak MiB (median / max) | Differences (text / times)',
                     '--- | --- | ---: | ---: | ---: | ---: | ---: | ---:'])
        for study,expected in plan(device):
            for row in rows(folder/'results'/device/study,device,study,expected):
                body.append(' | '.join(row))
    body.extend(preview_report(folder))
    body.extend(cooling(folder))
    body.extend(['','## Sensitivity to a single block','',
        'The Mac ran on a shared system. A file check overlapped part of the first Prefix1s block. A directory inventory overlapped part of the sixth Overlap block. The same load and thermal rules applied throughout. We kept every accepted block in the main results.', '',
        'As a supplementary check, we recomputed the median paired saving eight times, leaving out each block in turn. The range shows how much one block can move that statistic. It is not a confidence interval. Overlap compares the same six-window decoder with two scheduling changes switched off (3) and both switched on (2).','',
        'Mac study | Comparison | All eight blocks | Range across eight sets of seven',
        '--- | --- | ---: | ---:'])
    for name, comparison in [('Prefix1s','Ap'),('Overlap','32')]:
        body.append(' | '.join([name, ' → '.join(comparison), *sensitivity(folder/'results'/'M5'/name,*comparison)]))
    return '\n'.join(body)+'\n'

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('study',type=Path)
    p.add_argument('--check',type=Path)
    args = p.parse_args()
    assert __debug__
    result = document(args.study)
    if args.check:
        assert args.check.read_bytes()==result.encode()
    else:
        print(result,end='')
