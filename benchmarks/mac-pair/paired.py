"""Warm M5 long-window comparison. See README before timing."""
import argparse, hashlib, json, math, os, statistics as stats, subprocess, sys
from pathlib import Path

PLAN = 'e4dee675c3d7cec4c194b5096861074864b56d83791af2f4e07eaa86042b104f'
SDK = 'e2097ea7cca9e1457c927d16e3aea97053f0e3b0'
Q8 = '1f1364dd1aec55b3daca0e01cb2f1795b7ffa133'
ORDER = 'BAABABBA'
def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def validate(path):
    check(sha(path/'plan.json') == PLAN,'Unexpected input schedule')
    plan=json.loads((path/'plan.json').read_text())
    for item in plan:
        wav=path/item['file']
        check(sha(wav)==item['sha256'], 'Invalid WAV: '+item['id'])
        item['file']=str(wav)
        item['wav']=str(wav)
        item['prompt']=item['lang']
    return plan

def collect(path,engine,plan):
    lines=[json.loads(b) for b in path.read_bytes().splitlines() if b.strip()]
    check(lines[0]['event']=='start' and lines[-1]['event']=='done','Host did not finish')
    items=[x for x in lines if x['event'] in ['warm','item']]
    load,=[x for x in lines if x['event']=='load']
    if engine=='sdk':
        check(lines[0]['runtime']==SDK and lines[0]['revision']==Q8,'Unexpected SDK or asset revision')
        check(load['decoder_variant']=='v5' and load['cross_kv_loaded'] and load['alignment_loaded'],'v5, cross projection and timing head required')
        windows=[x for x in lines if x['event']=='window']
        check(len(windows)==33,'Unexpected SDK window count')
    for i,(item,r) in enumerate(zip(items,plan,strict=True)):
        check(item['id']==r['id'] and item['lang']=='en','Different request order')
        check(math.isfinite(item['seconds']) and item['seconds']>0,'Bad timer')
        check(item['text'].strip() and not item.get('capped_windows') and not item.get('capped'),'Truncated or empty output')
        if engine=='wn':
            check(item['frames']==r['frames'] and item['sha256']==r['sha256'],'Different WN input')
            check(item['words'] and not item['timing_warning'],'WN word timing missing')
        elif i:
            w=windows[i-1]
            check(w['id']==r['id'] and w['lo']==0 and w['hi']==r['frames'],'Different SDK window')
            check(w['text']==item['text'] and w['words'] and not item['alignment_errors'],'SDK timing missing')
    return sum(item['seconds'] for item in items[1:])

def summary(rows):
    return dict(pairs=len(rows),wn_s=stats.median(x['wn'] for x in rows),
                sdk_s=stats.median(x['sdk'] for x in rows),
                median_paired_reduction_pct=stats.median(100*(1-x['wn']/x['sdk']) for x in rows))

def verify_assets(a):
    root=Path(__file__).resolve().parent
    sources={'wn': a.model.resolve(), 'sdk': a.q8.resolve()}
    for engine,items in json.loads((root/'assets.json').read_text()).items():
        for rel,h in items.items():
            check(sha(sources[engine]/rel)==h,'Asset mismatch: '+rel)
    return sources

def run(a):
    sources=verify_assets(a)
    if a.check_assets:
        print("Model file hashes match both published revisions.")
        return
    q=a.output.resolve()
    plan=validate(a.audio.resolve())
    wn=a.wn.resolve()
    sdk=a.sdk.resolve()
    check((wn/'bench').is_file() and sdk.is_file(),'Build the two hosts before timing')
    for package in ('CohereEncoder','NanoBoundary','NanoCrossKV','NanoDecoderStep'):
        check((wn/'compiled'/(package+'.mlmodelc')/'coremldata.bin').is_file(),
              'Compiled WN assets missing. Run example/build.sh first.')
    q.mkdir(mode=0o700)
    (q/'inputs.json').write_text(json.dumps(plan))
    call={'wn':[wn/'bench',sources['wn'],wn/'compiled',q/'inputs.json'],
          'sdk':[sdk,sources['sdk'],q/'inputs.json','repeat']}
    rows=[]
    for i,order in enumerate(ORDER[:a.pairs],1):
        row={'round':i,'first':'wn' if order=='B' else 'sdk'}
        for engine in (['wn','sdk'] if order=='B' else ['sdk','wn']):
            folder=q/f'{i:02}-{engine}'
            folder.mkdir()
            home=q/('home-'+engine)
            home.mkdir(exist_ok=True)
            tmp=folder/'tmp'
            tmp.mkdir()
            env=dict(PATH='/usr/bin:/bin:/usr/sbin:/sbin', HOME=str(home), CFFIXED_USER_HOME=str(home),
                     TMPDIR=str(tmp)+'/',LAB_ENCODER='ane',LAB_PREFILL='1',LAB_BACKINGS='1')
            raw=folder/'events.jsonl'
            cmd=call[engine]
            # Network and model writes are unnecessary after setup.
            protected=[a.audio.resolve(),*sources.values(),wn,(wn/'compiled').resolve(),sdk.parent]
            rules='(version 1)(allow default)(deny network*)'+''.join(
                '(deny file-write* (subpath '+json.dumps(str(p),ensure_ascii=False)+'))' for p in protected)
            with raw.open('xb') as f,(folder/'stderr.txt').open('xb') as err:
                subprocess.run(['/usr/bin/sandbox-exec','-p',rules,*cmd],cwd=folder,env=env,
                               stdout=f,stderr=err,timeout=480,check=True)
            row[engine]=collect(raw,engine,plan)
            print(i,engine,round(row[engine],4),flush=True)
        rows.append(row)
        (q/'pairs.json').write_text(json.dumps(rows,indent=2)+'\n')
    report=summary(rows)
    report['wn_executable_sha256']=sha(wn/'bench')
    report['sdk_executable_sha256']=sha(sdk)
    report['smoke_only']=a.pairs<8
    print(json.dumps(report,indent=2))
    (q/'summary.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check-assets',action='store_true',help='Verify both model directories and exit.')
    for argument in ('model','q8'):
        p.add_argument('--'+argument,required=True,type=Path)
    for argument in ('audio','wn','sdk','output'):
        p.add_argument('--'+argument,type=Path)
    p.add_argument('--pairs',type=int,choices=[1,2,8],default=1)
    args=p.parse_args()
    if not args.check_assets and not all((args.audio,args.wn,args.sdk,args.output)):
        p.error('Timing requires --audio, --wn, --sdk and --output.')
    run(args)
