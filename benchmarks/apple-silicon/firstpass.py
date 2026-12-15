"""Compute first-pass and repeat-pass contrasts from existing single-window process records."""
from pathlib import Path
import csv,json,math,statistics as st,argparse
def read(p):
    with p.open(newline='')as f:return list(csv.DictReader(f))
def analyze(dir,device):
    key=json.loads((dir/'revealed/key.json').read_bytes())
    codes=key['map']
    arms=key['raw']
    assert arms==('ABTb' if device=='M5' else 'ABTx')
    inputs={}
    for x in read(dir/'per-clip.csv'):
        assert x['device']==device and x['study']=='Single' and x['suite']=='bench'
        inputs.setdefault((x['block'],x['code']),[]).append((x['pcm'],int(x['frames'])))
    assert len(inputs)==32 and len({tuple(s)for s in inputs.values()})==1
    samples=next(iter(inputs.values()))
    assert len(samples)==8 and samples[0][1]/16000==4.38 and round(sum(t for _,t in samples)/16000,2)==80.22
    points={}
    for row in read(dir/'process.csv'):
        i=int(row['block'])
        arm=codes[row['code']]
        assert (i,arm)not in points and row['device']==device and row['study']=='Single' and int(row['n'])==8
        assert int(row['flagged'])==int(row['missing'])==0
        load,first,start,warm,initial,repeat=[float(row[k])for k in ['load_ms','first_ms','start_ms','warmup_ms','load_and_warm_ms','run_ms']]
        assert all(v>0 and math.isfinite(v)for v in [load,first,start,warm,initial,repeat])
        assert first<warm and math.isclose(start,load+first) and math.isclose(initial,load+warm)
        points[i,arm]=[load,first,start,initial,repeat,initial+repeat]
    assert len(points)==32
    output=[]
    for arm in arms:
        p=[points[i,arm]for i in range(8)]
        output.append(arm+' | '+' | '.join(f'{st.median(a):,.1f}'for a in zip(*p)))
    output.extend(['','Paired saving and number of wins for '+arms[-1]+'. A negative number means more time was used.','',
                   'Comparison | Load + first clip | Load + first pass | Second pass alone | Load + both passes',
                   '--- | ---: | ---: | ---: | ---:'])
    for parent in arms[:-1]:
        cells=[parent+' → '+arms[-1]]
        for idx in [2,3,4,5]:
            savings=[100*(1-points[i,arms[-1]][idx]/points[i,parent][idx])for i in range(8)]
            cells.append(f'{st.median(savings):+.1f}% ({sum(s>0 for s in savings)}/8)')
        output.append(' | '.join(cells))
    return output
def render(root):
    out=['# How long does the first transcription take?','',
         'The timing of a repeated pass assumes a loaded model. A new process can still spend time preparing each function on its first call. Here we include that work. Each process runs the same eight recordings twice with word timestamps. The first clip is 4.38 seconds long. All eight together total 80.22 seconds.','',
         'These are the eight scored blocks of Single. OS caches were allowed. Interrupted launches are listed separately in the trial ledgers. The numbers exclude program launch, downloads, reading the audio, logging and gaps between calls. They are sums of timed stages inside each process. They do not predict first installation time or the time to a live partial transcript.','',
         'A is Whisper Notes, B is the typealias INT8 runner and T combines the typealias recognizer with a modified host and sparse word alignment. The new candidates b and x use Whisper Notes weights. Values are medians in milliseconds. We add time within each run before taking a median. A first call may include lazy loading.','']
    for side,label in [('M5','M5 MacBook Air'),('A14','iPhone 12 mini')]:
        path='Decoder-study/results/'+side+'/Single'
        out.extend(['## '+label,'',
            'Arm | Load | First clip alone | Load + first clip | Load + first pass | Second pass alone | Load + both passes',
            '--- | ---: | ---: | ---: | ---: | ---: | ---:'])
        out+=analyze(root/'results'/side/'Single',side)
        out+=['',f'[Process records]({path}/process.csv) · [Trial ledger]({path}/attempts.csv)','']
    out+=['The first call, the first pass and the repeat were timed in the original study. Load plus both passes is a descriptive follow-up. We did not measure a third pass in this study. Repeating the arithmetic cannot tell us when sustained use would break even.','',
          'Run '+chr(96)+'python3 -IB firstpass.py Decoder-study --check START.md'+chr(96)+' after verifying the decoder study.']
    return '\n'.join(out)+'\n'
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without optimization')
    cli=argparse.ArgumentParser()
    cli.add_argument('study',type=Path)
    cli.add_argument('--check',type=Path)
    args=cli.parse_args()
    data=render(args.study)
    if args.check:
        assert args.check.read_bytes()==data.encode()
        print('First pass and repeated pass agree')
    else:print(data,end='')
