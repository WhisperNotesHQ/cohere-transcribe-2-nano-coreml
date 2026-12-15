"""Within one session, pair the same implementation at the same position in each square."""
from pathlib import Path
from collections import defaultdict
from statistics import median
import argparse,json,csv,io
ROOT=Path(__file__).resolve().parent
def read(path):
    with path.open(newline='',encoding='utf-8')as stream:return list(csv.DictReader(stream))
def table(data):
    o=io.StringIO(newline='')
    w=csv.DictWriter(o,fieldnames=list(data[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(data)
    return o.getvalue()
def pair_runs(session,dev,task,raw,n,metric):
    equal=defaultdict(list)
    for row in raw:
        assert row['device']==dev
        equal[row['arm'],int(row['position'])].append(row)
    assert len(equal)==n*n
    out=[]
    for (arm,pos),samples in sorted(equal.items()):
        a,b=sorted(samples,key=lambda p:int(p['block']))
        assert int(a['block'])<n<=int(b['block'])<2*n
        t1,t2=[float(s[metric])for s in (a,b)]
        assert min(t1,t2)>0
        out.append(dict(session=session,device=dev,group=task,arm=arm,position=pos,
            earlier_block=int(a['block']),later_block=int(b['block']),earlier_ms=t1,later_ms=t2,
            symmetric_absolute_pct=200*abs(t2-t1)/(t1+t2)))
    return out
def data():
    out=[]
    for i,root in enumerate((ROOT.parent/'Decoder-study',ROOT),1):
        panel=ROOT.parent/('Six-way'if i==1 else'Repeat-panel')
        all_runs=read(panel/'runs.csv')
        for dev in ('M5','A14'):
            out.extend(pair_runs(i,dev,'Panel',[x for x in all_runs if x['device']==dev],6,'repeat_ms'))
            for task in ['Lengths','Lookups','Host','Buffers','Changes','Single'if i==1 else'Profiles',
                         'Start'if dev=='M5'else'Resident']:
                path=root/'results'/dev/task
                assert json.loads((path/'design.json').read_bytes())['suite']=='bench'
                names=json.loads((path/'revealed/key.json').read_bytes())['map']
                rows=[dict(x,arm=names[x['code']])for x in read(path/'process.csv')]
                assert all(int(r['n'])==8 for r in rows)
                out.extend(pair_runs(i,dev,task,rows,4,'run_ms'))
    assert len(out)==592
    return out
def page(items):
    lines=['# How much did the same program vary?','',
        'The eight audio clips always ran in the same order. Each schedule placed each implementation at every position twice. We paired the two runs for one implementation at one position and compared their repeat times. This gives four same-position pairs per arm in the component tests and six in the six-way comparison per device and session.','',
        'We divide the absolute difference by the mean of the two times. This table shows the median of those gaps and the largest observed gap. A larger number means more variation in the same program. These are descriptive checks added after looking at the timings. The blocks may have different predecessors and system conditions. Use the gaps as context when reading small timing differences. We leave the measured time savings unchanged.','',
        '| Same path | Mac 1 | Mac 2 | Phone 1 | Phone 2 |',
        '| --- | ---: | ---: | ---: | ---: |']
    for group,arm,label in [('Panel','A','Six-way, V1'),('Panel','V','Six-way, V2'),('Panel','B','Six-way, typealias INT8'),
                    ('Lookups','k','Unchanged lookups'),('Lookups','w','Token lookup only'),('Lookups','f','Both lookups'),
                    ('Lengths','p','Long function first'),('Lengths','y','Short function first')]:
        cells=[]
        for dev in ['M5','A14']:
            for session in (1,2):
                times=[r['symmetric_absolute_pct']for r in items if r['device']==dev and r['session']==session and r['arm']==arm and r['group']==group]
                assert len(times)==(6 if group=='Panel'else 4)
                cells.append(f'{median(times):.1f}% / {max(times):.1f}%')
        lines.append('| '+label+' | '+' | '.join(cells)+' |')
    lines+=['','Each cell shows median / maximum. The Mac is the M5 MacBook Air. The phone is the iPhone 12 mini. Columns 1 and 2 refer to separate schedules. The comparison excludes the first pass, workload groups with different audio per block and all preparation attempts. The [underlying table](same-position.csv) lists the two block numbers, times and gap for all 592 matches.','',
            'We ran the first Mac six-way session while the host was also managing phone tests. The follow-up Mac six-way session ran without active phone tests. Other activity on the computer remained possible. The [gate readings](../Six-way/environment.jsonl) and [follow-up readings](../Repeat-panel/environment.jsonl) document how the recorded system conditions varied. We cannot attribute a difference between the sessions to one cause.','',
            'Run `python3 -ISB spread.py --check` to recompute this analysis.','']
    return '\n'.join(lines)
if __name__=='__main__':
    if not __debug__:raise ValueError('Enable assertions')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check',action='store_true')
    params=p.parse_args()
    values=data()
    for name,value in [('VARIATION.md',page(values)),('same-position.csv',table(values))]:
        path=ROOT/name
        if params.check:assert path.read_bytes()==value.encode(),name
        else:
            with path.open('xb')as f:f.write(value.encode())
    print('Recomputed',len(values),'same-implementation pairs.')
