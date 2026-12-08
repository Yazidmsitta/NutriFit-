"""Download pinned candidate weights only, with published SHA256 checks."""
import json,hashlib,urllib.request
from pathlib import Path
CANDIDATES={
 'dish_vit_food101':('nateraw/food','8991abd49ea01ebf502aeda51d4f12a59c603e01',['config.json','preprocessor_config.json','pytorch_model.bin']),
 'dish_efficientnet_food101':('Lumia101/Food101-EfficientNet-B0','d93cc9941963656e17d49b0f6d642771dd30fef5',['config.json','model.safetensors']),
 'yolov8_foodseg':('magnusdtd/yolov8-foodseg103','cd5730d1f55638b304a9ec249931301e069d3f88',['yolov8_foodseg103.pt'])}
def main():
 out=Path('results/architecture_eval');out.mkdir(parents=True,exist_ok=True)
 snapshot=out/'preserved_files.json'
 if not snapshot.exists():
  files=[Path('best.pt'),*Path('results/segformer_prem').rglob('*'),Path('detect_food.py'),Path('segment_multiclass.py'),Path('recognize_food.py')]
  snapshot.write_text(json.dumps({str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.is_file()},indent=2),encoding='utf-8')
 for name,(repo,rev,files) in CANDIDATES.items():
  target=Path('models')/name;target.mkdir(parents=True,exist_ok=True)
  api=json.load(urllib.request.urlopen(f'https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true',timeout=30))
  manifest={'repo':repo,'revision':rev,'files':[]}
  for f in files:
   p=target/f;meta=next(x for x in api['siblings'] if x['rfilename']==f);expected=meta.get('lfs',{}).get('sha256')
   if not p.exists():
    with urllib.request.urlopen(f'https://huggingface.co/{repo}/resolve/{rev}/{f}',timeout=60) as response,p.with_suffix('.partial').open('wb') as output:
     while chunk:=response.read(1024*1024):output.write(chunk)
    p.with_suffix('.partial').replace(p)
   sha=hashlib.sha256(p.read_bytes()).hexdigest()
   if expected and expected!=sha:raise RuntimeError(f'Hash mismatch {p}')
   manifest['files'].append(dict(name=f,size=p.stat().st_size,sha256=sha,published_sha256=expected));print(name,f,p.stat().st_size,flush=True)
  (target/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
if __name__=='__main__':main()
