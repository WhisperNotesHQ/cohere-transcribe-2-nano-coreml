"""Read-only verification of the published reductions. No audio, network or model is needed."""
import sys,json,csv,hashlib,math,statistics,collections,zipfile,itertools
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from paired import readcsv,calc,STUDIES
from audit import parity
from quality import summarize_timing,summarize_text
def near(a,b):
 if str(a)==str(b):return True
 try:return math.isclose(float(a),float(b),rel_tol=1e-7,abs_tol=2e-5)
 except (TypeError,ValueError):return False
def equal(rows,computed,what):
 rows=list(rows);computed=list(computed)
 assert len(rows)==len(computed),(what,len(rows),len(computed))
 for idx,(original,reduced)in enumerate(zip(rows,computed)):
  assert set(original)==set(reduced),what
  for k,x in original.items():
   assert near(x,reduced[k]),(what,idx,k,x,reduced[k])
 print('verified',what,len(rows))
def validate_hashes(root):
 files={p.relative_to(root).as_posix():p for p in root.rglob('*') if p.is_file() and p.name!='CHECKSUMS' and '__pycache__'not in p.parts and not p.name.startswith('.')}
 listed={}
 for line in (root/'CHECKSUMS').read_text().splitlines():
  digest,key=line.split('  ',1)
  assert key not in listed and key in files and not files[key].is_symlink()
  assert hashlib.sha256(files[key].read_bytes()).hexdigest()==digest,key
  listed[key]=digest
 assert listed.keys()==files.keys()
 print('verified',len(files),'file digests')
def speed(folder,expected_devices,studies):
 proc=readcsv(folder/'process.csv')
 clips=readcsv(folder/'per-clip.csv')
 names=set(expected_devices)
 base={(x['device'],x['study'],x['block'],x['arm']):x for x in proc}
 assert {x['device']for x in proc}==names
 assert {x['study']for x in proc}==set(studies)
 assert len(proc)==len(base)==32*len(names)*len(studies)
 assert len(clips)==16*len(proc)
 fixed=[(x['id'],int(x['samples'])/16000)for x in readcsv(here/'samples.csv')if x['group']=='warm']
 by_key=collections.defaultdict(list)
 for row in clips:
  k=row['device'],row['study'],row['block'],row['arm']
  assert row['position']==base[k]['position']and int(row['tokens'])>0 and int(row['timed_spans'])>0
  assert float(row['wall_ms'])>=float(row['ttft_ms'])>0 and float(row['align_ms'])>0
  by_key[k].append(row)
 for k,entry in base.items():
  half=by_key[k];u=half[:8];w=half[8:]
  for seq,phase in ((u,'warm'),(w,'measured')):
   assert [(x['id'],float(x['audio_s']))for x in seq]==fixed
   assert all(x['phase']==phase for x in seq)
  load=float(entry['load_ms'])
  total=sum(float(x['wall_ms'])for x in u)
  first=float(u[0]['wall_ms'])
  assert min(load,float(entry['peak_MiB']))>0
  vals=dict(first_ms=first,startup_ms=load+first,first_pass_ms=total,startup_8_ms=load+total,
     warm_8_ms=sum(float(x['wall_ms'])for x in w),first_token_median_ms=statistics.median(float(x['ttft_ms'])for x in w),
     first_token_short_ms=statistics.median(float(x['ttft_ms'])for x in w if float(x['audio_s'])<6),
     first_token_long_ms=statistics.median(float(x['ttft_ms'])for x in w if float(x['audio_s'])>=6),
     align_ms=sum(float(x['align_ms'])for x in w),cpu_ms=sum(float(x['cpu_ms'])for x in w))
  assert all(near(z,entry[s])for s,z in vals.items()),k
 scored=collections.Counter((x['device'],x['study'],x['arm'])for x in readcsv(folder/'attempts.csv')if x['status']=='scored')
 assert scored==collections.Counter((x['device'],x['study'],x['arm'])for x in proc)
 print('verified',len(proc),'processes and',len(clips),'clip measurements')
 effects,interactions=calc(folder)
 equal(readcsv(folder/'contrasts.csv'),effects,'contrasts')
 if interactions:equal(readcsv(folder/'interactions.csv'),interactions,'interactions')
def fidelity(folder,core='ABGT',narrow=False,bootstrap=True,pairs=None):
 scores=readcsv(folder/'scores.csv')
 evidence={x['id']:x for x in readcsv(here/'samples.csv')if x['group']!='warm'}
 counts=collections.defaultdict(set)
 for x in scores:
  sample=evidence[x['id']]
  assert (sample['group'],sample['lang'],sample['text_sha256'])==(x['group'],x['lang'],x['normalized_sha256'])
  g=counts[x['device'],x['arm']]
  assert x['id']not in g;g.add(x['id'])
 assert all(set(evidence)==g for g in counts.values())
 equal(readcsv(folder/'errors.csv'),summarize_text(scores),'error summaries')
 for src,dst in [('comparisons','parity'),('timing-changes','timing-parity'),('time-hardware','time-hardware-parity'),('text-hardware','text-hardware-parity')]:
  if (folder/(src+'.csv')).is_file():equal(readcsv(folder/(dst+'.csv')),parity(readcsv(folder/(src+'.csv'))),dst)
 times=readcsv(folder/'times.csv')
 assert len(times)==2619*2*len(counts)
 indices=collections.defaultdict(set)
 manifest={x['id']:int(x['n'])for x in json.loads((here/'mf.json').read_bytes())}
 for x in times:
  group=x['device'],x['arm'],x['kind'];ix=x['clip'],int(x['ref_index'])
  assert group[:2] in counts and x['kind']in ('refined','ctc') and x['speaker']==ix[0][0]
  assert ix not in indices[group] and 0<=ix[1]<manifest[ix[0]]
  indices[group].add(ix)
  assert int(x['valid'])<=int(x['exact'])
  if int(x['valid']):
   assert all(math.isfinite(float(x[k]))for k in ('iou','start_delta_ms','end_delta_ms'))
   assert 0<=float(x['iou'])<=1
  else:assert x['iou']==x['start_delta_ms']==x['end_delta_ms']==''
 equal(readcsv(folder/'time-summary.csv'),summarize_timing(times,core),'timing summary')
 for path in folder.glob('time-all-*.csv'):
  dev=path.stem.split('-')[-1]
  order=list(dict.fromkeys(x['arm']for x in readcsv(path)))
  equal(readcsv(path),summarize_timing([v for v in times if v['device']==dev],order),'timing '+dev)
 if bootstrap:
  from paired_errors import paired_errors
  from paired_times import paired_times
  from audit import PAIRS
  equal(readcsv(folder/'paired-errors.csv'),paired_errors(scores,pairs or PAIRS),'paired error bootstrap')
  equal(readcsv(folder/'timing-uncertainty.csv'),paired_times(times,core),'paired timestamp bootstrap')
if __name__=='__main__':
 assert __debug__, 'Run without -O'
 validate_hashes(here)
 speed(here/'measurements',('M5','A14'),STUDIES)
 from verify_long import check as check_long
 check_long(here/'long',equal)
 from parent_tables import document
 assert document(here)==(here/'TABLES.md').read_text()
 for side in ('M5','A14'):
  part=[r for r in readcsv(here/'quality/short-summary.csv')if r['device']==side]
  pooled={r['arm']:r for r in readcsv(here/'quality/short-pooled.csv')if r['device']==side}
  assert set(pooled)==set('ABGT') and len(part)==12
  for arm,r in pooled.items():
   group=[x for x in part if x['arm']==arm]
   assert len(group)==3 and sum(int(x['n'])for x in group)==int(r['clips'])==66
   assert sum(int(x['nonempty'])for x in group)==int(r['nonempty'])==65
   assert 0<float(r['wall_p50_ms'])<=float(r['wall_p95_ms'])
   assert not r['faster_than_'+arm]
   for b in pooled.keys()-{arm}:
    assert 0<=int(r['faster_than_'+b])<=66-int(pooled[b]['faster_than_'+arm])<=66

 fidelity(here/'quality',core='AGT',bootstrap='--no-bootstrap' not in sys.argv)
 print('OK. This verifies the exported statistics, not the raw predictions against audio.')
