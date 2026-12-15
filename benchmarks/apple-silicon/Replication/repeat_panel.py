"""Compare both six-way sessions, preserving each schedule and its denominators."""
from pathlib import Path
from collections import Counter,defaultdict
from statistics import median
import sys,csv,json,io,argparse,hashlib,math,subprocess as sp
HERE=Path(__file__).resolve().parent
HOME=HERE.parent
sys.path.insert(0,str(HOME))
import robustness,workload_checks
FOLDERS=(HOME/'Six-way',HOME/'Repeat-panel')
def get(x):return json.loads(x.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def table(folder,name):
    with (folder/(name+'.csv')).open(encoding='utf-8',newline='')as f:return list(csv.DictReader(f))
def compare_sources():
    a,b=FOLDERS
    for name in ('source.sha256','adapters.json','AMENDMENT.md','prepare_sources.py','continuity.py'):
        assert sha(a/name)==sha(b/name)
    assert (a/'design.py').read_text().replace('WN-panel-27/','WN-panel-29/')==(b/'design.py').read_text()
    assert {p.name:sha(p)for p in (a/'bridges').iterdir()}=={p.name:sha(p)for p in (b/'bridges').iterdir()}
    first,second=[get(f/'fixed.json')for f in FOLDERS]
    for metadata,directory in zip((first,second),FOLDERS):
        for key,name in [('amendment','AMENDMENT.md'),('design','design.py'),('plan','PLAN.md')]:
            assert metadata.pop(key)==sha(directory/name)
    for dev in ('M5','A14'):
        assert first['devices'][dev].pop('order')!=second['devices'][dev].pop('order')
    assert first==second
def stable(folder):
    groups=defaultdict(Counter)
    for r in table(folder,'clips'):
        groups[r['device'],r['arm'],r['phase'],r['id'],r['lang'],r['sha'],r['frames']][r['text'],r['times'],r['labels']]+=1
    assert len(groups)==192 and all(sum(x.values())==12 for x in groups.values())
    return groups
def rescore(folder,session):
    rows=table(folder,'runs')
    comparisons=[]
    for item in table(folder,'paired'):
        if item['candidate']!='V':continue
        out=robustness.compare(item['device'],'Panel',item['reference'],'V',item['metric'],rows,12,item['paired_median_saved_pct'])
        for i in range(12):
            assert abs(out[f"block_{i:02}_saved_pct"]-float(item[f"block_{i:02}_pct"]))<1e-7
        comparisons.append(dict(session=session,**out))
    assert len(comparisons)==40
    return comparisons
def startup():
    events=[]
    for i,folder in enumerate(FOLDERS,1):
        records=defaultdict(list)
        for line in (folder/'events.jsonl').read_bytes().splitlines():
            r=json.loads(line)
            records[r['key']].append(r['row'])
        for line in (folder/'attempts.jsonl').read_bytes().splitlines():
            r=json.loads(line)
            if r['phase']!='smoke':continue
            rows=records[r['key']]
            ms=1000*rows[1]['seconds'] if len(rows)>=2 and rows[1]['phase']=='load'else ''
            events.append(dict(session=i,device=r['device'],arm=r['arm'],attempt=r['attempt'],
                position=r['position'],completed=r['success'],preparation_block_accepted=r['keep'],reason=r['reason'],load_ms=ms))
    return events
def build():
    compare_sources()
    sessions=[]
    for i,f in enumerate(FOLDERS,1):
        for name in ('recheck.py','continuity.py'):
            sp.run([sys.executable,'-ISB',name],cwd=f,check=True)
        sessions+=rescore(f,i)
    x,y=map(stable,FOLDERS)
    assert x.keys()==y.keys()
    consistency=[]
    for key in sorted(x):
        dev,arm,phase,clip,lang,digest,frames=key
        row=dict(device=dev,arm=arm,phase=phase,id=clip,lang=lang,sha256=digest,frames=frames)
        for which,idx in [('text',0),('times',1),('labels',2)]:
            aa,bb=({z[idx]for z in series[key]}for series in (x,y))
            row.update({which+'_variants_first':len(aa),which+'_variants_second':len(bb),which+'_set_equal':int(aa==bb)})
        consistency.append(row)
    a,b=[{(r['device'],r['arm']):r for r in table(f,'summary')}for f in FOLDERS]
    assert len(a)==12 and a.keys()==b.keys()
    workload_checks.PANEL=FOLDERS[1]
    combined,individual,by_pair=workload_checks.analyze()
    lines=['# Six implementations on a second schedule','',
        'We repeated all six paths after preparing the caches again. The device-specific binaries, model files, bridge code, word timing setting and eight recordings are identical. The second session uses two new balanced squares. We retained the [first](../Six-way/) and [second](../Repeat-panel/) sessions separately. Two schedules on one device provide repeated timings, not 24 independent devices or 192 independent recordings.','',
        'Each session has 12 matched blocks per device. Times below are the median of 12 sums, one per process, for the eight repeat calls. Peak includes model setup and both passes. A positive change means V2 saved time compared with the named implementation. The percentage is a median of paired changes. The count gives the number of blocks with a shorter V2 repeat.','']
    for dev,title in [('M5','M5 MacBook Air'),('A14','iPhone 12 mini')]:
        lines+=['## '+title,'',
            '| Implementation | First (s) | Second (s) | V2 saved, first | Wins | V2 saved, second | Wins | Peak MiB, first / second |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
        for tag in 'VABUSF':
            p,q=a[dev,tag],b[dev,tag]
            def pair(i):
                if tag=='V':return '— | —'
                m,=[m for m in sessions if m['session']==i and m['device']==dev and m['reference']==tag and m['metric']=='repeat_ms']
                return f"{m['paired_median_pct']:+.2f}% | {m['wins']}/12"
            lines.append(f"| {p['implementation']} | {float(p['repeat_ms'])/1000:.3f} | {float(q['repeat_ms'])/1000:.3f} | {pair(1)} | {pair(2)} | {float(p['peak_MiB']):.1f} / {float(q['peak_MiB']):.1f} |")
        lines+=['']
    unstable=[r for r in sessions if r['metric']=='repeat_ms' and not all(r[k]for k in ('order_direction_agrees','halves_direction_agree','omit_direction_agrees'))]
    flips=[]
    for r in sessions:
        if r['session']!=1:continue
        second,=[x for x in sessions if x['session']==2 and all(x[k]==r[k]for k in ('device','reference','metric'))]
        if r['paired_median_pct']*second['paired_median_pct']<=0:
            flips.append((r,second))
    lines+=['## Sensitivity','','See the [same-program check](VARIATION.md) for the spread when one implementation runs twice in the same position.','',
        f"{len(unstable)} of the 20 repeat-time contrasts changed direction or reached zero in at least one order, half-session or leave-one-block check. The [sensitivity table](panel-sensitivity.csv) contains all 80 paired estimates for setup through the first clip, setup through the first pass, repeat time and peak memory. The [input checks](panel-per-recording.csv) and [two-pass totals](panel-two-passes.csv) extend the [original analysis](../RECORDINGS.md) to the second session.",'']
    for r in unstable:
        lines.append(f"- {r['device']}, session {r['session']}, {a[r['device'],r['reference']]['implementation']} against V2")
    if unstable:lines.append('')
    lines+=[f"{len(flips)} of 40 comparisons across the four metrics changed direction between session medians or reached zero.",'']
    for r,z in flips:
        lines.append(f"- {r['device']}, {a[r['device'],r['reference']]['implementation']}, {r['metric']}, {r['paired_median_pct']:+.2f}% to {z['paired_median_pct']:+.2f}%")
    if flips:lines.append('')
    lines+=['## First use and output','',
        'The [preparation log](panel-preparation.csv) lists setup times from the two unscored preparation stages, including any interrupted blocks. These are incidental observations. We did not reset system caches, control compilation or start from a fresh OS install. Neither the preparation observations nor the scored first pass measures time from opening the app to a visible transcript.','']
    for dev in ('M5','A14'):
        s=[w for w in consistency if w['device']==dev and w['phase']=='measured']
        assert len(s)==48
        lines.append(f"- {dev}. Across six paths and eight recordings, {sum(1-r['text_set_equal']for r in s)}/48 path–recording combinations produced a different set of repeat texts between the two sessions. The corresponding count for exact word intervals was {sum(1-r['times_set_equal']for r in s)}/48.")
    lines+=['','The [output check](panel-output.csv) compares sets of hashes for the same path and recording across sessions. Agreement within one path does not tell us whether the words or timestamps are correct. Hash changes can include spelling, punctuation or small numerical differences. See the [14-language checks](../WORDS.md) for the recognition paths they cover.','',
        'Run `python3 -ISB repeat_panel.py --check` here to verify both six-way datasets and regenerate this page.','']
    return {'PANEL.md':'\n'.join(lines),'panel-sensitivity.csv':robustness.table(sessions),'panel-output.csv':robustness.table(consistency),
        'panel-preparation.csv':robustness.table(startup()),'panel-per-recording.csv':robustness.table(individual),
        'panel-two-passes.csv':robustness.table(by_pair)}
if __name__=='__main__':
    if not __debug__:raise ValueError('Enable assertions')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    for name,contents in build().items():
        path=HERE/name
        if args.check:assert path.read_bytes()==contents.encode(),name
        else:
            with path.open('xb')as f:f.write(contents.encode())
    print('Verified both sets of 144 timed processes, preparation and input sensitivity.')
