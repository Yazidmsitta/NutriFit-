"""Fetch only published upstream weights and verify exact size/SHA before installation.
The private final checkpoint is never fabricated or replaced by another model.
"""
import argparse,hashlib,json,os
from pathlib import Path
from uuid import uuid4
import requests
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--list',action='store_true');a=p.parse_args()
 manifest=json.loads((ROOT/'SmartNutriFit_FoodSeg/MODEL_MANIFEST.json').read_bytes());missing=[]
 for row in manifest['checkpoints']:
  relative=Path(row['path']);target=(ROOT/relative).resolve()
  if relative.is_absolute() or not target.is_relative_to(ROOT):raise ValueError('Model path outside repository')
  def valid():
   if not target.is_file() or target.stat().st_size!=row['bytes']:return False
   with target.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()==row['sha256']
  if target.exists():
   if not valid():raise ValueError('Existing model differs; preserved without overwrite: '+row['path'])
   print('OK',row['path']);continue
  if a.list:
   print('PUBLIC SOURCE' if row.get('source_url') else 'LOCAL TRANSFER REQUIRED',row['path'])
   continue
  if not row.get('source_url'):
   if row.get('required',True):missing.append(row['path'])
   print('MANUAL INSTALL REQUIRED',row['path']);continue
  if not row.get('required',True):continue
  target.parent.mkdir(parents=True,exist_ok=True);part=target.with_name(target.name+'.'+uuid4().hex+'.partial')
  size=0;h=hashlib.sha256()
  with requests.get(row['source_url'],stream=True,timeout=(10,90),verify=True) as response:
   response.raise_for_status()
   with part.open('xb') as f:
    for chunk in response.iter_content(1024*1024):
     if not chunk:continue
     size+=len(chunk)
     if size>row['bytes']:raise ValueError('Download exceeds expected size; original preserved')
     h.update(chunk);f.write(chunk)
  if size!=row['bytes'] or h.hexdigest()!=row['sha256']:raise ValueError('Downloaded weight is incomplete or differs; not installed')
  if target.exists():raise FileExistsError('Concurrent install; file preserved')
  os.rename(part,target);print('INSTALLED AND VERIFIED',row['path'])
 if missing:
  print('INCOMPLETE: the following required weights have no published download source:')
  for path in missing:print(path)
  return 1
 return 0
if __name__=='__main__':raise SystemExit(main())
