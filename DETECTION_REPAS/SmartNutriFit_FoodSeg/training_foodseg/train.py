"""Validate an independently prepared dataset, evaluate the source, then fine-tune."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit import parse_labels, digest
from PIL import Image
import numpy as np
import torch
import yaml
from ultralytics import YOLO

CHECKPOINT = ROOT/'models/yolov8_foodseg/yolov8_foodseg103.pt'

def validate(config_path, names):
    config = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    if config.get('nc') != 104 or config.get('names') != names:
        raise ValueError('Taxonomie diffÃ©rente du checkpoint Ã  104 classes.')
    base = Path(config['path'])
    if not base.is_absolute():
        base = config_path.parent/base
    manifest = json.loads((base/'provenance.json').read_bytes())
    records = manifest['images']
    known = {r['relative_path']: r for r in records}
    if len(known) != len(records):
        raise ValueError('Provenances dupliquÃ©es.')
    seen, groups, hashes, coverage = {}, {}, [], Counter()
    paths_seen = set()
    for split in ('train','val'):
        if config[split] != f'images/{split}':
            raise ValueError('Chemins attendus images/train et images/val.')
        images = sorted((base/config[split]).glob('*'))
        if not images:
            raise ValueError(f'Split {split} vide.')
        labels = list((base/'labels'/split).glob('*.txt'))
        if len({p.stem for p in images}) != len(images) or {p.stem for p in images} != {p.stem for p in labels}:
            raise ValueError('Paires image/label manquantes ou ambiguÃ«s.')
        for image in images:
            key = image.relative_to(base).as_posix()
            paths_seen.add(key)
            provenance = known[key]
            if provenance.get('annotation_status') not in ('human_verified', 'dataset_provided'):
                raise ValueError(f'Annotation non vÃ©rifiÃ©e : {key}')
            if not provenance.get('group_id') or not provenance.get('source'):
                raise ValueError(f'Origine et groupe de repas requis : {key}')
            group = provenance['group_id']
            if group in groups and groups[group] != split:
                raise ValueError('Vues du mÃªme repas dans plusieurs partitions.')
            groups[group] = split
            sha = digest(image)
            if sha != provenance.get('sha256') or sha in seen:
                raise ValueError('Empreinte incorrecte ou image dupliquÃ©e.')
            seen[sha] = split
            from prepare_foodseg103 import fingerprint as perceptual_fingerprint
            with Image.open(image) as original:
                fingerprint, thumbnail = perceptual_fingerprint(np.asarray(original.convert('RGB')))
            prior = [(other, other_thumbnail) for other_split, other, other_thumbnail in hashes
                     if other_split != split]
            if prior:
                distances = np.unpackbits(np.array([item[0] for item in prior]) ^ fingerprint, axis=1).sum(axis=1)
                for index in np.where(distances <= 8)[0]:
                    if np.sqrt(np.mean((thumbnail.astype(float)-prior[index][1])**2))/255 < .06:
                        raise ValueError(f'Similarité visuelle inter-partitions à vérifier : {key}')
            hashes.append((split,fingerprint,thumbnail))
            label = base/'labels'/split/(image.stem+'.txt')
            if digest(label) != provenance.get('label_sha256'):
                raise ValueError('Annotation diffÃ©rente de la provenance.')
            if provenance.get('annotation_status') == 'dataset_provided':
                if (not provenance.get('annotation_reference')
                        or provenance.get('conversion_min_iou', 0) < .98):
                    raise ValueError('Provenance de masque ou qualitÃ© de conversion insuffisante.')
                from prepare_foodseg103 import is_simple
                rows = []
                for line in label.read_text(encoding='utf-8').splitlines():
                    fields = line.split()
                    cid = int(fields[0])
                    points = np.array([float(v) for v in fields[1:]]).reshape(-1, 2)
                    if (cid not in names or cid == 0 or not np.isfinite(points).all()
                            or np.any(points < 0) or np.any(points > 1) or not is_simple(points)):
                        raise ValueError('Annotation du dataset invalide.')
                    rows.append(dict(class_id=cid))
                if not rows:
                    raise ValueError('Annotation du dataset vide.')
            else:
                rows = parse_labels(label,names)
            coverage.update((split,names[r['class_id']]) for r in rows)
    if set(known) != paths_seen:
        raise ValueError('Images en provenance absentes du dataset.')
    return dict(images=len(seen),groups=len(groups),
                annotations={str(k):v for k,v in coverage.items()})

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--run',type=Path,required=True)
    parser.add_argument('--train',action='store_true')
    parser.add_argument('--epochs',type=int,default=10)
    args = parser.parse_args()
    if not 1 <= args.epochs <= 10:
        parser.error('Ce script est configurÃ© pour un essai court de 1 Ã  10 Ã©poques.')
    model = YOLO(str(CHECKPOINT))
    counts = validate(args.data.resolve(),model.names)
    print(json.dumps(counts,indent=2))
    if not args.train:
        return
    if not torch.cuda.is_available():
        raise ValueError('CUDA requis pour cette expÃ©rience.')
    args.run.mkdir(parents=True,exist_ok=False)
    before = digest(CHECKPOINT)
    options = dict(data=str(args.data.resolve()),device=0,imgsz=640,batch=2,
                   workers=0,seed=42,deterministic=True,plots=True,project=str(args.run.resolve()))
    def metrics(m):
        return dict(box=m.box.results_dict if hasattr(m.box,'results_dict') else m.box.mean_results(),
                    mask=m.seg.mean_results(),summary=m.results_dict)
    baseline = model.val(name='baseline',**options)
    warm = YOLO(str(CHECKPOINT))
    warm.train(name='smoke',epochs=1,optimizer='AdamW',lr0=.0001,lrf=.1,
               freeze=10,patience=3,close_mosaic=0,**options)
    # Start the final experiment again from the original weights.
    candidate = YOLO(str(CHECKPOINT))
    candidate.train(name='finetune',epochs=args.epochs,optimizer='AdamW',lr0=.0001,lrf=.1,
                    freeze=10,patience=3,close_mosaic=0,**options)
    best = args.run/'finetune/weights/best.pt'
    final = YOLO(str(best)).val(name='candidate_validation',**options)
    result = dict(source_sha256=before,source_unchanged=digest(CHECKPOINT)==before,
                  best=str(best.resolve()),baseline=metrics(baseline),candidate=metrics(final),
                  dataset=counts)
    (args.run/'comparison.json').write_text(json.dumps(result,indent=2,default=str),encoding='utf-8')
    if not result['source_unchanged']:
        raise RuntimeError('Le checkpoint source a changÃ©.')

if __name__=='__main__':
    main()
