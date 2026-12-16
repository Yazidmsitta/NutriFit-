"""Download only pinned model files, never datasets or remote Python code."""
import hashlib,json,urllib.request
from pathlib import Path
MODELS={
 'segformer_light':('LightDestory/segformer-b0-finetuned-segments-food-oct-24v2','3511b7c2207055b8705792563cf4089a70985975',['config.json','preprocessor_config.json','model.safetensors']),
 'segformer_prem':('prem-timsina/segformer-b0-finetuned-food','7c488588ce24383b7c4026a71948df8747700bda',['config.json','preprocessor_config.json','pytorch_model.bin']),
}
def main():
 for name,(repo,revision,files) in MODELS.items():
  directory=Path('models')/name; directory.mkdir(parents=True,exist_ok=True)
  api=json.load(urllib.request.urlopen(f'https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true',timeout=30))
  manifest={'repo':repo,'revision':revision,'files':[]}
  for filename in files:
   destination=directory/filename
   if not destination.exists():
    url=f'https://huggingface.co/{repo}/resolve/{revision}/{filename}'
    with urllib.request.urlopen(url,timeout=60) as response, destination.with_suffix(destination.suffix+'.partial').open('wb') as output:
     while chunk:=response.read(1024*1024): output.write(chunk)
    destination.with_suffix(destination.suffix+'.partial').replace(destination)
   sha=hashlib.sha256(destination.read_bytes()).hexdigest()
   metadata=next(x for x in api['siblings'] if x['rfilename']==filename)
   expected=metadata.get('lfs',{}).get('sha256')
   if expected and expected!=sha: raise RuntimeError('SHA256 mismatch')
   manifest['files'].append({'name':filename,'size':destination.stat().st_size,'sha256':sha,'expected_lfs_sha256':expected})
   print(name,filename,destination.stat().st_size,sha,flush=True)
  (directory/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
if __name__=='__main__': main()
