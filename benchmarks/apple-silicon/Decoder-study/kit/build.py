"""Build the macOS runner and stage pinned local model files. No downloads."""
import argparse,os,sys,subprocess,stat,hashlib,zipfile,json,shutil,platform
from pathlib import Path
here=Path(__file__).resolve().parent
def digest(f):
 h=hashlib.sha256()
 with f.open('rb') as g:
  for b in iter(lambda:g.read(1048576),b''):h.update(b)
 return h.hexdigest()
def check(ok,msg):
 if not ok:raise ValueError(msg)
def models(root,wn,peer,only_int8=False):
 keys=json.loads((here/'pins.json').read_bytes())
 verify=keys['wn']
 check(wn.stat().st_size<520000000 and digest(wn)==verify['archive_sha256'],'expected pinned Whisper Notes model archive')
 directory=root/'data/model'
 directory.mkdir(exist_ok=False)
 packages=root/'packages'
 packages.mkdir(exist_ok=False)
 with zipfile.ZipFile(wn)as z:
  for path,h in verify['model'].items():
   check('..'not in Path(path).parts and not Path(path).is_absolute(),'invalid model path')
   info=z.getinfo('cohere-transcribe-2-nano-coreml/model/'+path)
   check(info.file_size<=520000000 and not stat.S_ISLNK(info.external_attr>>16),'not a model file')
   tgt=(packages if '/'in path else directory)/path
   tgt.parent.mkdir(parents=True,exist_ok=True)
   with z.open(info)as f,tgt.open('xb')as out:shutil.copyfileobj(f,out,1<<20)
   check(digest(tgt)==h,'asset mismatch '+path)
 for name in ('CohereEncoder','NanoCrossKV','NanoDecoderStep','NanoBoundary'):
  source=packages/(name+'.mlpackage')
  subprocess.run(['xcrun','coremlcompiler','compile',source,directory],check=True)
  check((directory/(name+'.mlmodelc/model.mil')).exists(),'compiler did not emit a model')
 for path,h in keys['typealias']['model'].items():
  if only_int8 and not path.startswith('int8_pure_ane/'):continue
  check('..'not in Path(path).parts and not Path(path).is_absolute(),'invalid peer path')
  src=peer/path
  check(src.is_file() and digest(src)==h,'expected pinned typealias asset '+path)
  out=root/'compare/pinned'/path
  out.parent.mkdir(parents=True,exist_ok=True)
  with src.open('rb') as f,out.open('xb')as dest:shutil.copyfileobj(f,dest,1<<20)
  check(digest(out)==h,'file changed '+path)
def binary(root):
 out=root/'NanoRunner'
 check(not out.exists() and not out.is_symlink(),'runner already exists')
 sdk=subprocess.check_output(['xcrun','--sdk','macosx','--show-sdk-path'],text=True).strip()
 subprocess.run(['xcrun','--sdk','macosx','swiftc','-parse-as-library','-O','-whole-module-optimization',
  '-j','2','-swift-version','5','-target','arm64-apple-macosx15.0','-sdk',sdk,'-module-cache-path',root/'modules',
  *sorted((here/'Sources').glob('*.swift')),'-o',out],check=True)
if __name__=='__main__':
 os.umask(0o077)
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('output',type=Path,help='Root created by prepare.py')
 ap.add_argument('wn_zip',type=Path)
 ap.add_argument('typealias_dir',type=Path,help='Root of the pinned peer snapshot')
 args=ap.parse_args()
 check(platform.system()=='Darwin' and platform.machine()=='arm64','macOS on Apple silicon required')
 check((args.output/'data/items.json').is_file(),'prepare inputs first')
 models(args.output.resolve(),args.wn_zip,args.typealias_dir)
 binary(args.output.resolve())
 print('Compiled and hashed all model inputs.')
