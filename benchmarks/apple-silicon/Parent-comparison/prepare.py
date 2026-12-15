"""Build inputs from local copies. This file does not fetch, upload or overwrite a dataset."""
from pathlib import Path
import re,os,sys,hashlib,io,tarfile,wave,json,csv,struct,argparse,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from normalizer import units
home=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def js(p):return json.loads(p.read_bytes())
def save(p,b):
 p.parent.mkdir(exist_ok=True,parents=True)
 with p.open('xb')as o:o.write(b)
def data(p,d):save(p,(json.dumps(d,sort_keys=True,ensure_ascii=False,indent=1)+'\n').encode())
def verify(test,msg):
 if not test:raise ValueError(msg)
def pcm(b):
 with wave.open(io.BytesIO(b),'rb')as w:
  verify((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,'NONE'),'expected mono PCM16 at 16 kHz')
  return w.readframes(w.getnframes())
def wav(b):
 buf=io.BytesIO()
 with wave.open(buf,'wb')as w:
  w.setparams((1,2,16000,len(b)//2,'NONE','not compressed'))
  w.writeframes(b)
 blob=buf.getvalue()
 verify(blob[44:]==b,'wav header')
 return blob
def speech(root,source,full):
 rows=list(csv.DictReader((home/'samples.csv').open()))
 base=[];a=[];groups=collections.defaultdict(list);refs={}
 lookup=js(source/'transcripts.json')if (source/'transcripts.json').is_file()else None
 for x in rows:
  g=x['group']
  if g!='warm'and not full:continue
  p=source/(x['pcm_sha256']+'.pcm')
  fw=source/(x['pcm_sha256']+'.wav')
  alias=Path(x['source'])
  verify(not alias.is_absolute() and '..'not in alias.parts,'bad manifest')
  local=source/alias
  if x['dataset']=='LibriSpeech':local=local.with_suffix('.wav')
  if p.is_file():b=p.read_bytes()
  else:
   path=fw if fw.is_file()else local
   verify(path.is_file(),'Supply '+str(local)+' or '+str(p))
   b=pcm(path.read_bytes())
  verify(sha(b)==x['pcm_sha256']and len(b)==int(x['samples'])*2,'PCM mismatch for '+x['id'])
  l=x['lang'];k=x['id']
  if lookup is not None:
   t=lookup[k]
   ref=(''if l in ('zh','ja','ko')else ' ').join(units(t,l))
   verify(sha(ref.encode())==x['text_sha256'],'normalized reference mismatch for '+k);refs[k]=[l,t]
  if g=='warm':
   a.append(b);fn='x%d-direct-final.wav'%len(base)
   v=wav(b);save(root/'data'/fn,v)
   base.append(dict(file=fn,frames=len(b)//2,id=k,lang=l,sha256=sha(v)))
  else:
   directory=root/'compare/twin/inputs' if g=='extra'else root/'refs'
   groups[g].append(item(directory,k,l,b))
 verify(len(base)==8,'expected eight clips')
 data(root/'data/items.json',base)
 if lookup is not None:data(root/'private/refs.json',refs)
 if full:
  verify([len(groups[g])for g in ['base','probes','extra']]==[544,28,560],'missing data')
  data(root/'refs/qa00.json',groups['probes'])
  for j in range(16):data(root/('refs/qa%02d.json'%(j+1)),groups['base'][j*34:(j+1)*34])
  for j in range(20):data(root/('compare/twin/inputs/f%02d.json'%j),groups['extra'][j*28:(j+1)*28])
 return a,[x['lang']for x in base]
def item(directory,key,lang,b):
 verify(re.fullmatch(r'[A-Za-z0-9_+-]+',key)and 640<=len(b)<=1120000 and len(b)%2==0,'bad item')
 filename=key+'.pcm'
 save(directory/filename,b)
 return dict(file=filename,id=key,frames=len(b)//2,sha256=sha(b),lang=lang)
def synthetic(root,samples,langs):
 dest=root/'compare/twin/inputs';pdir=root/'compare/probe'
 cuts=[];drift=[];stress=[]
 for cs in (150,199,204,450,499,503,580,599,603,1200,1499,1504,1599,1604,2750):
  for i,lang in enumerate(('en','zh','ja','vi')):
   verify(langs[i]==langs[i+4]==lang,'unexpected language order')
   b=(samples[i+4]+samples[i]+samples[i+4])[:320*cs]
   verify(len(b)==320*cs,'short source')
   cuts.append(item(pdir,'length_%04d_%s'%(cs,lang),lang,b))
 for j,(b,lang) in enumerate(zip(samples,langs)):
  for pad in (0,320,640):
   drift.append(item(dest,'d%02d_%04d'%(j,pad),lang,b'\0'*(pad*32)+b))
  fmt='<%dh'%(len(b)//2)
  quiet=struct.pack(fmt,*[round(x*10**(-30/20))for x in struct.unpack(fmt,b)])
  stress.append(item(dest,'quiet%d'%j,lang,quiet))
  stress.append(item(dest,'pause%d'%j,lang,b+b'\0'*96000+b))
 for seconds in (1,2,5,6,15,16,35):
  for lang in ('en','zh'):stress.append(item(dest,'silence%02d'%seconds+lang,lang,b'\0'*(seconds*32000)))
 data(pdir/'cases.json',cuts);data(dest/'stress.json',stress);data(dest/'drift.json',drift)
def mf(root,directory):
 parts=js(home/'mf-inputs.json')
 manifest=js(home/'mf.json')
 dest=root/'compare/twin/inputs'
 refs={};entries=[]
 for name,expected in sorted(parts.items()):
  verify(name in ['male.tar.gz','female.tar.gz'],'archive name')
  f=directory/name
  verify(f.stat().st_size<16000000 and sha(f.read_bytes())==expected,'MF digest')
  with tarfile.open(f,mode='r:gz')as t:
   blobs={}
   for member in t:
    if not member.isfile() or not re.fullmatch(r'[MF]-[0-9]{3}\.(?:wav|TextGrid)',member.name):continue
    verify(member.name not in blobs and member.size<1000000 and len(blobs)<820,'manifest mismatch')
    blobs[member.name]=t.extractfile(member).read()
   for header in manifest:
    key=header['id']
    if key+'.wav' not in blobs:continue
    tg=blobs[key+'.TextGrid'];b=pcm(blobs[key+'.wav'])
    verify(sha(b)==header['sha256'] and sha(tg)==header['textgrid_sha256'],'word tier source')
    tier=tg.decode().split('name = "words"')[1].split('item [')[0]
    spans=re.findall(r'intervals \[\d+\]:\s*xmin\s*=\s*(\S+)\s*xmax\s*=\s*(\S+)\s*text\s*=\s*"(.*?)"\s*(?:\n|$)',tier,re.S)
    verify(len(spans)==tier.count('intervals ['),'unreadable tier')
    words=[]
    for s,e,w in spans:
     u=units(w,'pt')
     if not u:continue
     verify(0<=float(s)<float(e)<=len(b)/32000+.001,'invalid word time')
     words.append([' '.join(u),float(s),float(e)])
    verify(len(words)==header['n'],'word count')
    refs[key]=words
    entries.append(item(dest,key,'pt',b))
 entries.sort(key=lambda x:x['id'])
 verify(len(refs)==399 and sum(map(len,refs.values()))==2619,'incomplete MF corpus')
 verify([x['id']for x in entries]==[x['id']for x in manifest],'order')
 data(root/'private/intervals.json',refs);data(dest/'timing.json',entries)
 for j in range(13):data(dest/('h%02d.json'%j),entries[j*32:(j+1)*32])
if __name__=='__main__':
 os.umask(0o077)
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('local',type=Path);p.add_argument('output',type=Path)
 p.add_argument('--full',action='store_true',help='Add the 544 + 28 + 560 speech evaluation cases.')
 p.add_argument('--mf',type=Path,help='Directory with the two unmodified MF archives.')
 args=p.parse_args()
 args.output.mkdir(parents=True,exist_ok=False)
 synthetic(args.output,*speech(args.output,args.local,args.full))
 if args.mf:mf(args.output,args.mf)
 print('Prepared verified local inputs.')
