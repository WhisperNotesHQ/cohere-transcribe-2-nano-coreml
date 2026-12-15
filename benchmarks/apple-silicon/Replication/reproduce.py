"""Re-score both schedules from per-process and per-input measurements. Standard library only."""
from pathlib import Path
from collections import defaultdict,Counter
from statistics import median
import csv, argparse, sys, json, hashlib
HERE=Path(__file__).resolve().parent
TOP=HERE.parent
D=TOP/'Decoder-study'
sys.path[:0]=[str(HERE),str(TOP),str(D/'evaluation'),str(D/'compare6')]
import spec, paired_plan as pp, audit_trials, runtime_tables as v
from paired_plan import sha,openjson
SINGLE={'M5':'b','A14':'x'}
PARALLEL={'M5':'2','A14':'1'}
NAMES={'M5':'M5 MacBook Air','A14':'iPhone 12 mini'}
def same_inputs(x,y):
    return set(x)==set(y) and all(Counter(x[k])==Counter(y[k])for k in x)
def combinations(device):
    v2=SINGLE[device]
    out=[('Single','Profiles','A'+v2,'Repeat speech'),('Transfer','Transfer','A'+v2,'New recordings'),
         ('Prefix1s','Prefix1s','Ap','Short prefixes'),('Prefix2s','Prefix2s','Ap','Longer prefixes')]
    if device=='M5':out+=[('Long','Capacity','A2','Long file, six lanes'),('Capacity','Capacity','A1','Long file, two lanes')]
    else:out+=[('Long','Long','A1','Long file, two lanes')]
    out.extend((t,t,pair,task)for t,pair,task in v.effects(device)if t!='Lanes')
    return out
def validate(root,device):
    for n,tmp,raw,s in spec.rows(device):
        x=root/'results'/device
        assert openjson(x/'plan.json')==spec.schedule(device)
        folder=x/n
        audit_trials.check(folder)
        pin=openjson(folder/'study.json')
        prior=D/'results'/device/'Single'
        previous=openjson(prior/'study.json')
        assert pin['kind']=='diagnostic'and pin['plan']==sha(x/'plan.json')
        assert pin['protocol']==sha(root/'PROTOCOL.md')
        assert pin['cool_s']==s
        for k in ('program','source','code','temperature','inputs'):assert pin[k]==previous[k],(device,n,k)
        extra=n in ('TwoShort','TwoLong')or(device=='A14'and n=='Profiles')
        assert (pin['fixture_list']!=previous['fixture_list'])==extra
        refs=openjson(root/'controls'/device/'artifacts.json')
        assert pin['fixture_list']==refs['supplement' if extra else 'original']
        design,key=pp.plan(spec.SEED,device,n,tmp,raw,{})
        assert design==openjson(folder/'design.json')
        actual=openjson(folder/'revealed/key.json')
        assert key['map']==actual['map']and actual['seed']==spec.SEED
        assert actual['raw']==raw
        assert len(pp.table(folder/'process.csv'))==8*len(raw)
    verify_controls(root,device)
def verify_controls(root,dev):
    d=root/'controls'/dev
    r=openjson(d/'artifacts.json')
    name='design.json'if dev=='A14'else'roster.json'
    assert r['changed_file']==name
    assert sha(d/('before-'+name))==r['before']
    assert sha(d/('after-'+name))==r['after']
    old=openjson(d/('before-'+name))
    new=openjson(d/('after-'+name))
    if dev=='A14':
        assert 'b' not in old['configs']
        old['configs']['b']=openjson(root/'controls/M5/design.json')['configs']['b']
    else:
        for j in '2345':
            assert old[j]=='cross6'
            old[j]='cross2'
    assert old==new
    planes=openjson(d/'planes.json')
    assert planes['cross2']==[2,448,352,1]
    flags=openjson(d/'options.json')
    assert [flags[x]for x in '12345']==[6,6,0,2,4]
    roster=openjson(d/('after-roster.json'if dev=='M5'else'roster.json'))
    assert all(roster[i]=='cross2' for i in '12345')
def observations(root,dev,name,pair):
    study=root/'results'/dev/name
    mapping=openjson(study/'revealed/key.json')['map']
    by_input=defaultdict(lambda:defaultdict(list))
    for x in pp.table(study/'per-clip.csv'):
        arm=mapping[x['code']]
        if arm not in pair:continue
        u=(x['id'],x['pcm'],x['lang'],int(x['frames']))
        by_input[u][arm].append((int(x['block']),x['text'],x['times'],x['labels'],x['ids']))
    assert by_input and all(set(p)==set(pair)for p in by_input.values())
    assert all([f[0]for f in p[pair[0]]]==[f[0]for f in p[pair[1]]]for p in by_input.values())
    return by_input
def mismatch_sets(data,pair):
    left,right=pair
    return {k for k,x in data.items()if any(i[1:3]!=j[1:3] for i,j in zip(x[left],x[right]))}
def measure(root,dev,n,pair,metric='run_ms'):
    a,b=pair
    groups,_,_=v.get(root,dev,n)
    x,y=([float(row[metric])for row in groups[c]]for c in (a,b))
    assert all(v>0 for v in x+y)
    before=[int(i['position'])<int(j['position'])for i,j in zip(groups[a],groups[b])]
    effect=pp.contrast(x,y,before)
    orig=[r for r in pp.table(root/'results'/dev/n/'revealed/effects.csv')if (r['a'],r['b'],r['metric'])==(a,b,metric)]
    if orig:
        official,=orig
        for field in ('saved_pct','ref_first_pct','cand_first_pct','win','passes'):
            assert abs(float(official[field])-effect[field])<1e-7,(field,n)
    return effect
def both(a,b):
    if a['passes'] and b['passes']:return 'clear in both'
    if a['saved_pct']*b['saved_pct']<=0:return 'direction changed'
    if min(a['saved_pct'],b['saved_pct'])<0:return 'slower in both medians'
    return 'positive medians only'
def details(root):
    results,discrepancies,changes,extras=[],[],[],[]
    for dev in NAMES:
        for first,last,pair,label in combinations(dev):
            a,b=pair
            one=v.summary(D,dev,first,a,b)
            two=v.summary(root,dev,last,a,b)
            one_obs=observations(D,dev,first,pair)
            two_obs=observations(root,dev,last,pair)
            assert set(one_obs)==set(two_obs),(dev,first,last,pair)
            assert all(len(one_obs[u][a])==len(two_obs[u][a])for u in one_obs)
            e1=measure(D,dev,first,pair)
            e2=measure(root,dev,last,pair)
            assert e1['passes']==one['timing_pass']and e2['passes']==two['timing_pass']
            identity=dict(device=dev,first=first,second=last,reference=a,candidate=b,question=label)
            changed1=mismatch_sets(one_obs,pair)
            changed2=mismatch_sets(two_obs,pair)
            for u in sorted(changed1|changed2):
                key,sha256,lang,frames=u
                discrepancies.append(dict(**identity,item=key,sha256=sha256,language=lang,frames=frames,
                    first_text_or_timing_diff=int(u in changed1),second_text_or_timing_diff=int(u in changed2)))
            result=dict(**identity,reading=both(e1,e2),same_diff_inputs=len(changed1&changed2),first_only=len(changed1-changed2),second_only=len(changed2-changed1))
            for c in pair:
                for field,j in [('text',1),('times',2),('labels',3),('tokens',4)]:
                    count=sum(Counter(z[j]for z in one_obs[u][c])!=Counter(z[j]for z in two_obs[u][c])for u in one_obs)
                    changes.append(dict(**identity,arm=c,field=field,distinct_inputs=len(one_obs),different_input_sets=count))
            for i,record in enumerate([one,two],1):
                for f,w in record.items():
                    if f not in ('device','workload','baseline','candidate'):
                        result[f's{i}_{f}']=w
            results.append(result)
            for metric in ['run_ms','cpu_ms','peak_MiB']+(['load_and_warm_ms']if first=='Single'else[]):
                for index,source,name in [(1,D,first),(2,root,last)]:
                    effect=measure(source,dev,name,pair,metric)
                    # The arm identifiers are separate from the two measured medians.
                    for side in ('reference','candidate'):
                        effect[side+'_median']=effect.pop(side)
                    extras.append(dict(**identity,session=index,metric=metric,**effect))
    return results,changes,discrepancies,extras
def controls(root):
    out=[]
    for dev in NAMES:
        match=[('Profiles',p,'8 clips','single') for p in ('Ap','Ab','Ax','px','pb','bx')]
        t='TwoShort'if dev=='M5'else'Overlap'
        u='TwoLong'if dev=='M5'else'Long'
        match+=[(t,p,'8 clips','2')for p in ('34','35','32')]
        match+=[(u,p,'33 windows','2')for p in ('A1','34','31')]
        if dev=='M5':
            match+=[('Matched',p,'8 clips','6')for p in ('34','35','32')]
            match+=[('Overlap',p,'33 windows','6')for p in ('34','35','32')]
        for name,pair,work,lanes in match:
            c=v.summary(root,dev,name,*pair)
            obs=observations(root,dev,name,pair)
            out.append(dict(**c,input=work,lanes=lanes,
                  inputs_sha256=pp.digest(sorted((u,len(x[pair[0]]))for u,x in obs.items()))))
    for r in out:
        if r['device']=='M5'and r['lanes']!='6':
            other,=[x for x in out if x['device']=='A14' and all(x[q]==r[q]for q in ('input','lanes','baseline','candidate'))]
            assert r['inputs_sha256']==other['inputs_sha256']
    return out
def fmt(value):return f"{value:+.2f}%"
def explain(results,obs,extra,config):
    lines=['# What repeated on a new schedule?','',
        'We repeated the measurements on the same M5 MacBook Air and iPhone 12 mini with the same programs and a new, balanced order. These runs check sensitivity to timing, scheduling and the chosen settings. The speech inputs and devices are the same. See the [protocol](PROTOCOL.md) and [separate repeat of all six implementations](PANEL.md).','',
        'Each percentage is the median time saved across eight paired blocks. A negative change is a slowdown. The count reports how often the candidate took less time. We call a reduction clear in both sessions only if each passed the original descriptive rule, including the check in both orders. This rule is a consistency screen for timing alone. The [full results](sessions.csv) also report changes in output, absolute times and peak memory.','']
    interrupted=[]
    lines+=['[Load times and excluded attempts](LOADS.md) include startup ranges, phone launches that did not qualify, and a sensitivity check that leaves out one paired block at a time.','']
    for name,*_ in spec.rows('A14'):
        location='results/A14/'+name+'/attempts.csv'
        attempts=pp.table(HERE/location)
        for r in attempts:
            if r['outcome']!='receipt-copy-interrupted':continue
            block,number=int(r['block']),int(r['attempt'])
            related=[s for s in attempts if s['block']==r['block']]
            withdrawn=[s for s in related if s['attempt']==r['attempt']]
            measured=[s for s in related if s['measured']=='1']
            assert len(withdrawn)==int(r['position'])+1 and all(s['measured']=='0'for s in withdrawn)
            assert r['sha256'] and r['exit']==r['wall_s']==''
            assert measured and len(measured)>=len(withdrawn)
            assert all(number<int(s['attempt']) for s in measured)
            assert [s['code']for s in withdrawn]==[s['code']for s in measured[:len(withdrawn)]]
            interrupted.append((name,location,block,number,len(withdrawn)))
    assert {('Lookups',4,0,3),('Resident',5,0,4)}<={(z,b,n,k)for z,l,b,n,k in interrupted}
    lines+=['In the 224-clip transfer test, V1 and V2 agreed on all 5,322 word intervals on the same device. [Twelve intervals differed between devices](CROSS-DEVICE.md), in both versions and both sessions.','']
    lines+=['Two kinds of interruption were kept separate. In addition to thermal exclusions, the first host copy of some completed phone logs was empty. We retrieved the completed logs from the same launches and checked the run identifiers. We excluded every process in each affected attempt, including the recovered process, then repeated that block in its original order. The controller had exited before recording a duration and exit code for those copies. Both fields remain blank. Block and attempt numbers start at zero.','']
    for name,location,block,number,count in interrupted:
        lines.append(f'* [{name}]({location}), block {block}, attempt {number}. Excluded {count} launches.')
    lines.append('')
    for dev,title in NAMES.items():
        lines+=['## '+title,'',
             '| Question | Pair | First | Wins | Second | Wins | Timing |',
             '| --- | --- | ---: | ---: | ---: | ---: | --- |']
        for r in results:
            if r['device']==dev:
                lines.append(f"| {r['question']} | {r['reference']} → {r['candidate']} | {fmt(r['s1_paired_saving_pct'])} | {r['s1_wins']}/8 | {fmt(r['s2_paired_saving_pct'])} | {r['s2_wins']}/8 | {r['reading']} |")
        lines+=['']
    lines+=['## Same workload and settings','',
        'The first scheduling test used six lanes and a 33-window file on the Mac, two lanes and eight clips on the phone. That comparison cannot isolate the device. These additional controls use the same input files and the specified number of lanes. All pairs use the second schedule. The [controls table](controls.csv) includes output differences and order-specific changes.','',
        'A is the original. In the single-window rows, b is the Mac choice and x is the phone choice. The change from b to x measures the effect of selecting the phone profile. For queues, 3 runs sequential stages, 4 prepares the next input early and 5 handles alignment separately. Both 2 and 1 enable both changes in the two-lane controls. Tag 1 always uses two lanes. See [the exact profile and roster changes](controls/).','',
        '| Input | Lanes | Pair | M5 Air | Wins | 12 mini | Wins |',
        '| --- | ---: | --- | ---: | ---: | ---: | ---: |']
    for r in config:
        if r['device']!='M5':continue
        matches=[p for p in config if p['device']=='A14' and all(p[q]==r[q]for q in ('input','lanes','baseline','candidate'))]
        val,w=('—','—') if not matches else (fmt(matches[0]['paired_saving_pct']),str(matches[0]['wins'])+'/8')
        lines.append(f"| {r['input']} | {r['lanes']} | {r['baseline']} → {r['candidate']} | {fmt(r['paired_saving_pct'])} | {r['wins']}/8 | {val} | {w} |")
    lines+=['','The six-lane tests ran only on the Mac. We did not change the mobile memory limits. The Mac long-file comparison includes capacity controls. The phone comparison includes two-lane scheduling controls. The long-file group contains different companion arms in the two sessions.','',
        '## Repeated output checks','',
        'The [complete list](output-differences.csv) records any input where text or word intervals differed within either session for the comparisons above. We match the audio digest, identifier, language and sample count before comparing the two sessions. A preview here is one prefix and does not measure a complete recording or final transcription.','',
        '| Device | Task | Pair | First text / intervals | Second text / intervals | Different in both | Unique inputs |',
        '| --- | --- | --- | ---: | ---: | ---: | ---: |']
    for r in results:
        if r['first'] not in ('Prefix1s','Prefix2s','Transfer','Long','Single') and not(r['same_diff_inputs']+r['first_only']+r['second_only']):continue
        lines.append(f"| {NAMES[r['device']]} | {r['first']} | {r['reference']} → {r['candidate']} | {r['s1_text_diff']} / {r['s1_word_time_diff']} | {r['s2_text_diff']} / {r['s2_word_time_diff']} | {r['same_diff_inputs']} | {r['s1_distinct_inputs']} |")
    lines+=['','Text and interval counts refer to paired observations. The last two columns count unique inputs. The preview has no word alignment. See the [same arm across sessions](within-arm.csv) for changes in exact output on the same audio, including word labels and token identifiers. [Other metrics](metrics.csv) include CPU, peak footprint and setup with the first pass for Single.','',
        'Run `python3 -ISB reproduce.py --check` here to regenerate all tables above and check order, temperature, program digests, input identity and every eight-block analysis. The adjacent [decoder study](../Decoder-study/) supplies the unchanged measurement code.','']
    return '\n'.join(lines)
def build(root,check):
    for dev in NAMES:validate(root,dev)
    results,changes,differences,metrics=details(root)
    config=controls(root)
    summary=explain(results,changes,differences,config)
    docs={'README.md':summary,'sessions.csv':v.csv_text(results),'within-arm.csv':v.csv_text(changes),
        'output-differences.csv':v.csv_text(differences),'metrics.csv':v.csv_text(metrics),'controls.csv':v.csv_text(config)}
    for name,data in docs.items():
        f=root/name
        if check:assert f.read_bytes()==data.encode(),name
        else:
            with f.open('xb')as stream:stream.write(data.encode())
    print('Checked',len(results),'cross-session contrasts and',len(config),'profile and lane controls.')
if __name__=='__main__':
    if not __debug__:raise ValueError('Enable assertions')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check',action='store_true')
    build(HERE,p.parse_args().check)

