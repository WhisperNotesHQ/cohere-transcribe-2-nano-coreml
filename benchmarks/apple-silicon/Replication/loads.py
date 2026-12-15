"""Post-hoc check of loading and sensitivity to any one paired block. Standard library only."""
import argparse, csv, gzip, hashlib, io, json, math, statistics
from collections import defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
TASKS=(('controlled','Single'),('replication','Profiles'))
DEVICES=(('M5','M5 MacBook Air','b'),('A14','iPhone 12 mini','x'))

def read(p):
    with p.open(encoding='utf-8',newline='')as s:return list(csv.DictReader(s))
def save(file,text,check):
    if check:
        if file.read_bytes()!=text.encode():raise ValueError(file.name)
    else:file.write_bytes(text.encode())
def require(ok,context):
    if not ok:raise ValueError(context)
def csv_text(items):
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=list(items[0]),lineterminator='\n')
    w.writeheader();w.writerows(items)
    return s.getvalue()
def folder(task,d):
    root=HERE.parent/'Decoder-study' if task=='Single' else HERE
    return root/'results'/d/task
def extract(receipts):
    out=[]
    for series,task in TASKS:
        idx={r['run']:r for r in read(receipts/(series+'-index.csv')) if r['run'].split('/')[2]==task}
        sums={run:hashlib.sha256()for run in idx}
        events=defaultdict(list)
        with gzip.open(receipts/(series+'.jsonl.gz'),'rb')as stream:
            for line in stream:
                row=json.loads(line)
                key=row['run']
                if key not in idx:continue
                sums[key].update(line)
                x=row['entry']
                if x.get('phase')=='load':events[key].append(x['seconds'])
        for run,item in sorted(idx.items()):
            require(sums[run].hexdigest()==item['export_sha256'],run)
            values=events[run]
            require(len(values)<=1,run)
            if values:require(math.isfinite(values[0])and values[0]>=0,run)
            out.append(dict(study=task,device=run.split('/')[1],sha256=item['source_sha256'],
                            load_s=repr(values[0])if values else ''))
    return csv_text(out)
def analyze(records):
    keys={(x['study'],x['device'],x['sha256']):x['load_s'] for x in records}
    require(len(keys)==len(records),'duplicate inputs')
    table=[];summary=[];phones=[];sensitivity=[]
    for _,task in TASKS:
        for device,title,chosen in DEVICES:
            root=folder(task,device)
            arms=json.loads((root/'revealed/key.json').read_bytes())['map']
            process={(r['block'],r['code']):r for r in read(root/'process.csv')}
            require(len(process)==32,'scored launch count')
            attempts=read(root/'attempts.csv')
            used=defaultdict(list);removed=[];excluded=0;skipped=0
            for r in attempts:
                if not r['sha256']:
                    require(r['outcome']=='precondition' and r['measured']=='0' and not r['exit'] and not r['wall_s'],'unexpected missing receipt')
                    skipped+=1
                    continue
                t=keys.pop((task,device,r['sha256']))
                require(r['arm']==arms[r['code']],'arm')
                if r['measured']=='1':
                    item=process.pop((r['block'],r['code']))
                    require(r['outcome']=='complete' and t!='' and math.isclose(float(t)*1000,float(item['load_ms']),abs_tol=1.e-7),'scored time')
                    used[r['arm']].append(item)
                else:
                    excluded+=1
                    if t:
                        removed.append((float(t),r['arm']))
                if device=='A14':
                    phones.append(dict(study=task,block=r['block'],attempt=r['attempt'],position=r['position'],arm=r['arm'],
                                   included=r['measured'],outcome=r['outcome'],load_s=t,sha256=r['sha256']))
            require(not process and all(len(group)==8 for group in used.values()),'groups')
            peak=max(removed,default=None)
            summary.append(f"| {title} | {task} | {skipped} | {len(attempts)-skipped} | {excluded} | {len(removed)} | "+
                           (f"{peak[0]:.2f} s ({peak[1]})" if peak else "—")+" |")
            def by(arm,field):
                return {int(r['block']):float(r[field]) for r in used[arm]}
            for arm in sorted(used):
                a=list(by(arm,'load_ms').values())
                b=list(by(arm,'load_and_warm_ms').values())
                table.append(f"| {title} | {task} | {arm} | {min(a)/1000:.3f} | {statistics.median(a)/1000:.3f} | {max(a)/1000:.3f} | {statistics.median(b)/1000:.3f} |")
            for field,metric in [('load_and_warm_ms','Load + first pass'),('run_ms','Repeat pass')]:
                x,y=by('A',field),by(chosen,field)
                require(set(x)==set(y)==set(range(8)),'incomplete pairing')
                gains=[100*(1-y[i]/x[i])for i in range(8)]
                medians=[statistics.median(gains[:i]+gains[i+1:])for i in range(8)]
                sensitivity.append(f"| {title} | {task} | A → {chosen} | {metric} | {statistics.median(gains):+.2f}% | {min(medians):+.2f}% | {max(medians):+.2f}% |")
    require(not keys,'unexpected launches')
    note=['# How variable was model loading?','',
        'We looked at this after seeing long loads on the phone. The scored results use the original inclusion rules. Single and Profiles are two sessions on the same eight clips after setup. The machines could reuse system caches. Neither session estimates a typical first install.','',
        '## What the scored runs include','',
        'Values are seconds. Each row covers eight separate processes. Load ends before the first transcription. The last column adds the time for the first pass over all eight clips within each process, then takes the median. The repeat pass runs in the same process.','',
        '| Device | Session | Arm | Load min | Load median | Load max | Load + first pass |',
        '| --- | --- | --- | ---: | ---: | ---: | ---: |',*table,'',
        'A is the original release. The chosen single-clip profiles are b on Mac and x on iPhone. B is typealias INT8. T is the hybrid trial and p is an intermediate configuration. See [the study](README.md) for the full protocol.','',
        '## What happened outside those runs','',
        'A failed precondition or temperature check invalidates a whole block, including earlier completed launches in the same attempt. Skipped entries failed a precondition before launch. Some processes stopped before emitting a load event. We retain those rows with a blank load. The last column reports the longest observed load among excluded launches only. It includes neither a download nor subsequent transcription. The traces do not tell us how much time went into OS compilation or cache preparation.','',
        '| Device | Session | Skipped | Launched | Excluded | Excluded with load | Largest excluded load |',
        '| --- | --- | ---: | ---: | ---: | ---: | ---: |',*summary,'',
        'See [each iPhone launch](phone-loads.csv) and [all recorded loads](load-events.csv). The SHA-256 keys match the two studies’ attempt ledgers. Do not count exclusions as zero or use these maxima as a representative startup cost.','',
        '## Does one scored block drive the result?','',
        'We omitted each of the eight pairs in turn, keeping the other seven. The last two columns span the eight recalculated medians. Positive values mean less time with the chosen profile. This sensitivity check does not estimate a population confidence interval.','',
        '| Device | Session | Pair | Scope | All eight | Low | High |',
        '| --- | --- | --- | --- | ---: | ---: | ---: |',*sensitivity,'',
        'Run ' + chr(96)+'python3 -ISB loads.py --check'+chr(96)+' from this directory to recompute the tables and the phone ledger from the recorded events and scored process files.','']
    return '\n'.join(note),csv_text(phones)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--receipts',type=Path)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    dest=HERE/'load-events.csv'
    if args.receipts:save(dest,extract(args.receipts),args.check)
    doc,ledger=analyze(read(dest))
    save(HERE/'LOADS.md',doc,args.check)
    save(HERE/'phone-loads.csv',ledger,args.check)
    print('Load ledger, all admitted blocks and leave-one-out ranges checked.')
