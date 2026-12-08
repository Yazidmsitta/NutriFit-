"""Audit existing annotations without rewriting source data."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from collections import Counter
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from PIL import Image
import torch
import ultralytics
from ultralytics import YOLO
from annotation_masks_105 import validate_polygon

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def parse_labels(path, names):
    rows = []
    for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        values = line.split()
        if not values:
            continue
        cid = int(values[0])
        if str(cid) != values[0] or cid not in names or cid == 0:
            raise ValueError(f'Ligne {number}, classe incompatible avec le modèle à 104 classes.')
        coords = [float(v) for v in values[1:]]
        if len(coords) % 2:
            raise ValueError(f'Ligne {number}, coordonnées impaires.')
        points = [coords[i:i+2] for i in range(0, len(coords), 2)]
        validate_polygon(cid, points)
        rows.append(dict(class_id=cid, points=points))
    if not rows:
        raise ValueError('Aucune région.')
    return rows

def run():
    model_path = ROOT/'models/yolov8_foodseg/yolov8_foodseg103.pt'
    before = digest(model_path)
    model = YOLO(str(model_path))
    records = []
    for review in sorted((ROOT/'annotation_work_105/reviewed').glob('*/review.json')):
        data = json.loads(review.read_bytes())
        record = dict(review=str(review), photo=data.get('photo'), reviewed=data.get('reviewed'),
                      errors=[], classes={}, source_hash=data.get('image_sha256'))
        images = [p for p in review.parent.iterdir() if p.suffix.lower() in ('.jpg','.png','.jpeg')]
        try:
            if len(images) != 1:
                raise ValueError('Une image attendue.')
            image = images[0]
            record['image'] = str(image)
            record['hash_matches'] = digest(image) == data.get('image_sha256')
            with Image.open(image) as im:
                im.verify()
            label = image.with_suffix('.txt')
            record['label'] = str(label)
            record['regions'] = len(label.read_text().splitlines())
            record['classes'] = dict(Counter(int(line.split()[0]) for line in label.read_text().splitlines() if line.strip()))
            rows = parse_labels(label, model.names)
            expected = data.get('rows', [])
            if len(rows) != len(expected):
                raise ValueError('Nombre de lignes différent du JSON de revue.')
            for a, b in zip(rows, expected, strict=True):
                if a['class_id'] != b['class_id'] or not np.allclose(a['points'], b['points'], rtol=0, atol=5.1e-9):
                    raise ValueError('Polygone différent du JSON de revue.')
            if not record['hash_matches']:
                raise ValueError('Empreinte image différente de la revue.')
        except (ValueError, OSError, KeyError, IndexError) as error:
            record['errors'].append(str(error))
        record['eligible_for_104'] = record['reviewed'] is True and not record['errors']
        records.append(record)
    folders = {}
    for name in ('datasets/kiwi_foodseg103_104','annotation_work/dataset','annotation_work_105/dataset'):
        folders[name] = {f'{kind}/{split}': len(list((ROOT/name/kind/split).glob('*')))
                         for kind in ('images','labels') for split in ('train','val')}
    result = dict(torch=torch.__version__, ultralytics=ultralytics.__version__,
                  cuda=torch.cuda.is_available(),
                  cuda_memory=torch.cuda.mem_get_info() if torch.cuda.is_available() else None,
                  checkpoint=str(model_path), sha256=before, task=model.task, names=model.names,
                  head=type(model.model.model[-1]).__name__, folders=folders, exports=records,
                  source_unchanged=before==digest(model_path))
    destination = Path(__file__).with_name('audit.json')
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    for r in records:
        print(r['photo'], r['reviewed'], r['eligible_for_104'], r['classes'], r['errors'])
    print('Audit', destination)

if __name__ == '__main__':
    run()
