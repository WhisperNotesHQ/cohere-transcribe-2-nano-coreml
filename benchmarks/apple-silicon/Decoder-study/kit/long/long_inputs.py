"""Reconstruct windows of the diagnostic workload from PCM16 mono 16 kHz WAVs."""
import csv,hashlib,io,wave,json,sys,re
from pathlib import Path
def read(f):
 with f.open(newline='')as x:return list(csv.DictReader(x))
def pcm(f):
 with wave.open(str(f),'rb')as w:
  assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,'NONE')
  return w.readframes(w.getnframes())
def hashb(b):return hashlib.sha256(b).hexdigest()
def dump(f,rows):
 with f.open('x')as o:json.dump(rows,o,indent=1);o.write('\n')
def data(path,source,dest):
 assert __debug__
 parts=read(path/'long_parts.csv')
 assert len(parts)==184
 audio=b'';cat=pcm(source)if source.is_file()else None
 cursor=0
 for j,x in enumerate(parts):
  k=x['utterance_id'];assert re.fullmatch(r'[0-9]+-[0-9]+-[0-9]+',k)
  start,end=int(x['lo']),int(x['hi'])
  assert start==cursor and end-start==int(x['frames']) and j+1==int(x['segment_order'])
  b=cat[start*2:end*2]if cat is not None else pcm(source/(k+'.wav'))
  assert hashb(b)==x['pcm_sha256']and len(b)==(end-start)*2
  audio+=b;cursor=end
 assert cursor==14447120 and (cat is None or audio==cat)
 assert len(audio)==28894240
 dest.mkdir(parents=True,exist_ok=True)
 cursor=0;manifest=[]
 for j,x in enumerate(read(path/'long_windows.csv')):
  start,end=int(x['lo']),int(x['hi'])
  assert start==cursor and end-start==int(x['frames']) and j==int(x['window_index'])
  b=audio[start*2:end*2]
  assert hashb(b)==x['pcm_sha256']and end-start<=560000
  key='long%02d'%j
  with (dest/(key+'.pcm')).open('xb')as fd:fd.write(b)
  manifest.append(dict(id=key,file=key+'.pcm',sha256=hashb(b),frames=end-start,lang='en'))
  cursor=end
 assert cursor==14447120 and len(manifest)==33
 # The unmodified runner's additional-speech mode consumes 20 parts.
 for i in range(20):
  dump(dest/('f%02d.json'%i),manifest[33*i//20:33*(i+1)//20])
 print('Verified',len(parts),'sources,',len(manifest),'windows,',cursor,'frames')
 return manifest
if __name__=='__main__':
 data(Path(__file__).resolve().parent,Path(sys.argv[1]),Path(sys.argv[2])/'compare/twin/inputs')
