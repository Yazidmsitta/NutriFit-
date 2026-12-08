"""Compare YOLO predictions before and after class-wise mask suppression."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from smartnutrifit.postprocessing import mask_iou, filter_masks, filter_sauce_inside_egg, apply_postprocessing

ROOT = Path(__file__).resolve().parents[1]


def probability(text):
    value = float(text)
    if not 0 <= value <= 1:
        raise argparse.ArgumentTypeError('Le seuil doit être compris entre 0 et 1.')
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, default=ROOT / 'training_foodseg/runs/foodseg103_long_50epochs/weights/best.pt')
    parser.add_argument('--image', type=Path, default=ROOT / 'repas_test2.png')
    parser.add_argument('--output', type=Path, default=ROOT / 'training_foodseg/runs/postprocessing_test')
    parser.add_argument('--conf', type=probability, default=.10)
    parser.add_argument('--mask-iou', type=probability, default=.80)
    parser.add_argument('--filter-mode', choices=('iou', 'combined', 'combined-crossclass'), default='iou')
    parser.add_argument('--ios', type=probability, default=.90)
    args = parser.parse_args()
    for path in (args.model, args.image):
        if not path.is_file():
            parser.error(f'Fichier absent : {path}')
    if args.output.exists():
        parser.error(f'Dossier existant : {args.output}. Choisissez un nouveau --output.')
    from ultralytics import YOLO
    with args.model.open('rb') as stream:
        checkpoint_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
    model = YOLO(str(args.model))
    if model.task != 'segment':
        parser.error('Un modèle de segmentation est requis.')
    result = model.predict(str(args.image), imgsz=960, conf=args.conf,
                           device=0, retina_masks=True, save=False, verbose=False)[0]
    classes = result.boxes.cls.cpu().numpy().astype(int).tolist()
    scores = result.boxes.conf.cpu().numpy().tolist()
    if classes and result.masks is None:
        raise RuntimeError('Des boîtes existent, mais les masques sont absents.')
    masks = (result.masks.data.cpu().numpy() > .5 if result.masks is not None
             else np.empty((0, *result.orig_shape), dtype=bool))
    if len(masks) != len(classes) or masks.shape[1:] != tuple(result.orig_shape):
        raise RuntimeError('Les masques ne correspondent pas aux détections ou à la photo.')
    retained, suppressed = apply_postprocessing(
        classes, result.names, scores, masks, args.filter_mode, args.mask_iou, args.ios)
    records = [dict(id=i, class_id=cid, name=result.names[cid], confidence=scores[i],
                    mask_area_pixels=int(masks[i].sum()))
               for i, cid in enumerate(classes)]
    same_class = []
    for first in range(len(records)):
        for second in range(first + 1, len(records)):
            if classes[first] != classes[second]:
                continue
            intersection = int(np.count_nonzero(masks[first] & masks[second]))
            smallest_area = min(records[first]['mask_area_pixels'],
                                records[second]['mask_area_pixels'])
            same_class.append(dict(
                first_id=first, second_id=second,
                class_id=classes[first], name=result.names[classes[first]],
                first_score=scores[first], second_score=scores[second],
                first_area_pixels=records[first]['mask_area_pixels'],
                second_area_pixels=records[second]['mask_area_pixels'],
                intersection_pixels=intersection,
                mask_iou=mask_iou(masks[first], masks[second]),
                ios=float(intersection / smallest_area) if smallest_area else 0.0))
    cross_class = []
    retained_ids = set(retained)
    for first in range(len(records)):
        for second in range(first + 1, len(records)):
            if classes[first] == classes[second]:
                continue
            intersection = int(np.count_nonzero(masks[first] & masks[second]))
            first_area = records[first]['mask_area_pixels']
            second_area = records[second]['mask_area_pixels']
            smallest_area = min(first_area, second_area)
            cross_class.append(dict(
                first_id=first, second_id=second,
                first_class_id=classes[first], second_class_id=classes[second],
                first_name=result.names[classes[first]],
                second_name=result.names[classes[second]],
                first_score=scores[first], second_score=scores[second],
                first_area_pixels=first_area, second_area_pixels=second_area,
                intersection_pixels=intersection,
                mask_iou=mask_iou(masks[first], masks[second]),
                ios=float(intersection / smallest_area) if smallest_area else 0.0,
                first_retained=first in retained_ids,
                second_retained=second in retained_ids,
                action='diagnostic_only'))
    filtered = result[retained] if retained else result[np.array([], dtype=int)]
    args.output.mkdir(parents=True, exist_ok=False)
    result.save(filename=str(args.output / 'avant_filtrage.png'))
    filtered.save(filename=str(args.output / 'apres_filtrage.png'))
    with args.model.open('rb') as stream:
        unchanged = hashlib.file_digest(stream, 'sha256').hexdigest() == checkpoint_hash
    payload = dict(model=str(args.model.resolve()), image=str(args.image.resolve()),
                   checkpoint_sha256=checkpoint_hash, checkpoint_unchanged=unchanged,
                   parameters=dict(imgsz=960, confidence=args.conf, mask_iou=args.mask_iou,
                                   device=0, retina_masks=True, filter_mode=args.filter_mode, ios=args.ios),
                   execution_device=str(result.boxes.data.device),
                   before_count=len(records), after_count=len(retained),
                   before=records, after=[records[i] for i in retained],
                   suppressions=suppressed, same_class_overlaps=same_class,
                   different_class_overlaps=cross_class,
                   note='Before refers to Ultralytics outputs after its built-in box NMS. Experimental class-wise filtering compares against retained higher-confidence masks only. IoU mode uses Mask IoU; combined mode uses Mask IoU OR IoS, strictly above their thresholds. In combined-crossclass mode only, lower-score sauce covered strictly above 95 percent by a retained egg is also removed. Scores are uncalibrated.')
    (args.output / 'comparaison_postprocessing.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    print(f'Détections {len(records)} → {len(retained)}. Résultats : {args.output.resolve()}')


if __name__ == '__main__':
    main()
