"""Select the same whole short recordings on the authors' machines and in the public replay."""
from pathlib import Path
import csv,collections
from prepare import item,sha,pcm,home
def prepare_short(source,output):
 assert __debug__
 out=[]
 counts=collections.Counter()
 for row in csv.DictReader((home/'samples.csv').read_text().splitlines()):
  if row['group']not in ('base','extra')or not 32000<int(row['samples'])<=96000:continue
  key=row['pcm_sha256']
  original=Path(row['source'])
  assert not original.is_absolute()and '..'not in original.parts
  if row['dataset']=='LibriSpeech':original=original.with_suffix('.wav')
  p=source/(key+'.pcm')
  w=source/(key+'.wav')
  b=p.read_bytes() if p.is_file()else pcm((w if w.is_file()else source/original).read_bytes())
  assert sha(b)==key and len(b)==int(row['samples'])*2
  out.append(item(output,row['id'],row['lang'],b))
  counts[row['dataset']]+=1
 assert len(out)==len(set(x['id']for x in out))==len(set(x['sha256']for x in out))==66
 assert counts=={'google/fleurs':58,'LibriSpeech':8}
 return out
