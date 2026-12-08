"""Evaluate segmentation metrics of the fine-tuned checkpoint before experimental filtering."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT = ROOT / 'training_foodseg/runs/foodseg103_long_50epochs/weights/best.pt'
DATA = ROOT / 'training_foodseg/foodseg103_yolo_v2/data.yaml'
OUTPUT = ROOT / 'training_foodseg/runs/evaluation_classes'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    output = args.output.resolve()
    for path in (CHECKPOINT, DATA):
        if not path.is_file():
            raise FileNotFoundError(path)
    if output.exists():
        raise FileExistsError(f'Dossier existant à conserver : {output}')
    source_hash = digest(CHECKPOINT)
    model = YOLO(str(CHECKPOINT))
    if model.task != 'segment' or len(model.names) != 104:
        raise ValueError('Le checkpoint entraîné doit être un modèle de segmentation à 104 classes.')
    names = dict(model.names)
    output.mkdir(parents=True, exist_ok=False)
    evaluated_count = {}
    def remember_validation(validator):
        evaluated_count['seen'] = int(validator.seen)
    model.add_callback('on_val_end', remember_validation)
    try:
        metrics = model.val(
            data=str(DATA.resolve()), split='val', imgsz=640, batch=2,
            device=0, workers=0, seed=42, deterministic=True, plots=True,
            project=str(output.parent.resolve()), name=output.name, exist_ok=True)
        # Metric arrays are indexed by evaluated classes, not necessarily by the
        # 104 class IDs. Never substitute global average AP for an absent class.
        evaluated = {int(cid): index for index, cid in enumerate(metrics.seg.ap_class_index)}
        targets = np.asarray(metrics.nt_per_class)
        images = np.asarray(metrics.nt_per_image)
        rows = []
        for cid, name in sorted(names.items()):
            count = int(targets[cid]) if cid < len(targets) else 0
            image_count = int(images[cid]) if cid < len(images) else 0
            index = evaluated.get(cid)
            values = metrics.seg.class_result(index) if index is not None else (None,) * 4
            rows.append(dict(
                class_id=cid, name=name, validation_instances=count,
                validation_images=image_count,
                status='evaluated' if index is not None else 'absent_from_validation' if count == 0 else 'unavailable',
                precision=float(values[0]) if values[0] is not None else None,
                recall=float(values[1]) if values[1] is not None else None,
                map50=float(values[2]) if values[2] is not None else None,
                map50_95=float(values[3]) if values[3] is not None else None))
        with (output / 'segmentation_classes.csv').open('x', newline='', encoding='utf-8-sig') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        result = dict(
            checkpoint=str(CHECKPOINT), checkpoint_sha256=source_hash,
            data=str(DATA), data_sha256=digest(DATA), imgsz=640, split='val',
            validation_images_seen=evaluated_count['seen'],
            requested_validation_images=1607,
            expected_count_matches=evaluated_count['seen'] == 1607,
            metrics_scope='Ultralytics YOLO segmentation validation, before experimental post-processing.',
            precision_recall_note='Ultralytics selects its precision/recall operating point from validation curves.',
            per_class_ap_note='map50 and map50_95 columns contain class AP, not averages across all classes.',
            training_epochs_note='Training duration is user-reported; validation does not infer epoch count from the filename.',
            global_metrics={key: float(value) for key, value in metrics.results_dict.items()},
            classes=rows)
        (output / 'evaluation.json').write_text(
            json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
        print(f'Images réellement évaluées : {result["validation_images_seen"]}')
        if not result['expected_count_matches']:
            print('Attention : le nombre évalué diffère des 1 607 images attendues.')
        print('Classe | P masque | R masque | AP50 masque | AP50-95 masque')
        for row in rows:
            if row['name'] in ('egg', 'avocado', 'steak', 'pie'):
                values = [f'{row[key]:.5f}' if row[key] is not None else 'N/D'
                          for key in ('precision', 'recall', 'map50', 'map50_95')]
                print(row['name'], *values, row['status'], sep=' | ')
    finally:
        if digest(CHECKPOINT) != source_hash:
            raise RuntimeError('L’empreinte du checkpoint évalué a changé.')


if __name__ == '__main__':
    main()
