"""Generate the reader's tables from the verified study exports. No local transcripts required."""
import csv,json,statistics as st,math,sys
from pathlib import Path
here=Path(__file__).resolve().parent
def data(p):
 with p.open(newline='')as f:return list(csv.DictReader(f))
def load(p):
 f=p/'revealed'
 return (json.loads((f/'key.json').read_bytes())['raw'],{r['code']:r for r in data(f/'totals.csv')},
  {(r['a'],r['b'],r['metric']):r for r in data(f/'effects.csv')},{(r['a'],r['b']):r for r in data(f/'differences.csv')})
def num(v,places=1):
 return f'{float(v):,.{places}f}'
def signed(v):
 return f'{float(v):+.1f}%'
def gate(x):
 return 'Yes' if int(x)else 'No'
def timing(w,q,link):
 arms,t,e,d=load(q)
 name=q.name
 w('### '+name+'\n')
 w('Arm | Timed work (ms) | CPU (ms) | Peak (MiB) | Load (ms) | Load + first (ms) | Warm-up (ms) | Fallbacks')
 w('--- | ---: | ---: | ---: | ---: | ---: | ---: | ---:')
 for a in arms:
  row=t[a]
  values=[num(row[k])if float(row[k])>0 else '—' for k in ['run_ms','cpu_ms','peak_MiB','load_ms','start_ms','warmup_ms']]
  w(' | '.join([a,*values,row['retry']]))
 w('\nReference → candidate | Time saved | Middle 50% | Wins | Reference first | Candidate first | Text differences | Word time differences | Timing rule | Strict rule')
 w('--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---:')
 limit=arms[1:]
 if name=='Capacity':desired=['A1','A2','A9','12','29']
 elif name=='Long'and len(arms)==4:desired=[a+arms[-1]for a in arms[:-1]]+[arms[0]+a for a in arms[1:-1]]
 elif name in ('Single','Transfer','Short'):desired=[a+arms[-1]for a in arms[:-1]]+[arms[0]+a for a in arms[1:-1]]
 elif name=='Scale'and len(arms)==4:desired=['A'+a for a in limit]+[arms[1]+a for a in arms[-2:]]+['12']
 elif name in ('Host','Lookups','Start','Overlap'):desired=[arms[a]+arms[b]for a,b in [(0,1),(0,2),(1,3),(2,3),(0,3)]]
 elif name in ('Lengths','Resident'):desired=[a+b for a,b in zip(arms,arms[1:])]+[arms[0]+arms[-1]]
 elif name=='Changes':desired=['gp','jp','np']
 elif name=='Buffers':desired=[x+'p'for x in arms[1:]]
 else:desired=[arms[0]+a for a in limit]
 for a,b in desired:
  x=e[a,b,'run_ms']
  y=d[a,b]
  words='—' if name in ('Prefix1s','Prefix2s')else y['times']+'/'+y['rows']
  w(' | '.join([a+' → '+b,signed(x['saved_pct']),signed(x['q25_pct'])+' to '+signed(x['q75_pct']),
     x['win']+'/8',signed(x['ref_first_pct']),signed(x['cand_first_pct']),y['text']+'/'+y['rows'],words,gate(x['passes']),gate(x['strict'])]))
 attempts=data(q/'attempts.csv')
 excl=sum(int(a['measured'])==0 for a in attempts)
 w(f'\n[All paired effects]({link}/revealed/effects.csv) · [Output checks]({link}/revealed/differences.csv) · [Trial ledger]({link}/attempts.csv) with {len(attempts)-excl} scored entries and {excl} excluded.\n')
def document(root):
 text=[]
 w=text.append
 w('# Measurements by device and workload\n')
 w('Each timing value is a median across eight valid blocks. Time saved is the median of the eight within-block percentages. A positive value means the candidate used less time. Subtracting or dividing two displayed medians can give a different result. The middle half of the paired percentages describes variability. The two order columns split the pairs according to which implementation ran first.\n')
 w('The timing rule requires at least seven wins, a median time saving of at least 3% and a positive median in both orders. The strict rule also checks agreement on token IDs, text, labels, intervals, alignment and status, with no flagged candidate or missing intervals. A timing pass by itself says nothing about accuracy. We report repeated observations in the difference columns. An input repeated eight times contributes eight observations. The detailed tables include distinct input counts.\n')
 w('Single repeats 80.22 seconds of speech. Transfer, Scale and the two preview workloads vary the audio by block. Short repeats 66 recordings. Long, Capacity and Lanes use 33 fixed windows. Overlap uses those windows on Mac and the original eight clips on iPhone. Other ablations use the eight clips. First refers to the first warm-up call when separately timed. Fallbacks are totals. See the [protocol](evaluation/PROTOCOL.md) and [component definitions](evaluation/ABLATION.md).\n')
 for phase in ('final','ablation'):
  for side,label in [('M5','M5 MacBook Air'),('A14','iPhone 12 mini')]:
   w('## '+label+' · '+('Confirmation' if phase=='final' else 'Component checks')+'\n')
   for name,suite,arms,cool in json.loads((root/'plans'/(side+'-'+phase+'.json')).read_bytes())['runs']:
    rel=f'results/{side}/{name}'
    timing(w,root/rel,rel)
   if phase=='ablation':w(f'[Two-factor estimates for {label}](results/{side}/factorial.csv)\n')
 return '\n'.join(text)
if __name__=='__main__':
 if sys.argv[1:] == ['--check']:assert document(here)==(here/'TABLES.md').read_text()
 elif len(sys.argv)==1:print(document(here),end='')
 else:raise SystemExit('Run without arguments, or use --check')

