"""Upgrade saved exclusions from exact historic masks; preserve every old version."""
import argparse,json
from pathlib import Path
from smartnutrifit.detection_corrections import CorrectionStore,recover_legacy
ROOT=Path(__file__).resolve().parent

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');args=p.parse_args()
 output=ROOT/'results/manual_detection_corrections_migration_v2.json'
 if output.exists():raise FileExistsError('Existing migration report protected')
 store=CorrectionStore(ROOT/'results/manual_detection_corrections');rows=[]
 for file in sorted(store.directory.glob('*.json')):
  entry=store.load(file.stem);upgraded,count=recover_legacy(entry['ignored'],file.stem,ROOT/'results/nutrition/photo')
  row=dict(image_sha256=file.stem,exclusions=len(entry['ignored']),recovered=count,unrecoverable=sum('mask_data' not in x for x in upgraded),written=False)
  if args.apply and count:
   saved=store.save(file.stem,upgraded,entry['revision']);row.update(written=True,revision=saved['revision'])
  rows.append(row)
 report=dict(applied=args.apply,photos=rows,note='Only exact historic mask and exact uploaded image hash recover geometry. No original predictions changed. Old JSON versions remain in history.')
 output=ROOT/'results/manual_detection_corrections_migration_v2.json'
 if output.exists():raise FileExistsError('Existing migration report protected')
 output.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
