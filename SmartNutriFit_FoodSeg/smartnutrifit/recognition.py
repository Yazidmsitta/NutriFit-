from smartnutrifit.portions import group_portions
"""Reusable local recognition service. No nutrition or dish-to-ingredient inference."""
import hashlib
import json
import os
from pathlib import Path
import numpy as np
import cv2
from smartnutrifit.multiscale import fuse
from smartnutrifit.postprocessing import apply_postprocessing
from PIL import Image, ImageDraw
import torch
from transformers import AutoImageProcessor, AutoModelForImageClassification
os.environ.setdefault('YOLO_CONFIG_DIR', str(Path(__file__).resolve().parents[1] / 'config'))
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]

class RecognitionPipeline:
    """Load once, call predict repeatedly. Serialize calls per instance (YOLO is stateful)."""
    def __init__(self, device='cuda:0', root=ROOT, profile=None):
        self.root = Path(root)
        self.profile = profile or os.environ.get('SMARTNUTRIFIT_RECOGNITION', 'trained')
        if self.profile not in ('trained', 'legacy'):
            raise ValueError('SMARTNUTRIFIT_RECOGNITION must be trained or legacy.')
        os.environ.setdefault('YOLO_CONFIG_DIR', str(self.root / 'config'))
        self.device = torch.device(device)
        if self.device.type == 'cuda' and not torch.cuda.is_available():
            raise RuntimeError('CUDA unavailable; no automatic CPU fallback. Use --device cpu explicitly.')
        vit_dir = self.root / 'models/dish_vit_food101'
        yolo_dir = self.root / 'models/yolov8_foodseg'
        self.provenance = {}
        for key, folder, weight in [('vit', vit_dir, 'pytorch_model.bin'), ('yolo', yolo_dir, 'yolov8_foodseg103.pt')]:
            manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
            expected = next(f['sha256'] for f in manifest['files'] if f['name'] == weight)
            digest = hashlib.sha256((folder / weight).read_bytes()).hexdigest()
            if digest != expected:
                raise RuntimeError(f'Weight integrity mismatch: {folder / weight}')
            self.provenance[key] = dict(repository=manifest['repo'], revision=manifest['revision'], sha256=digest)
        self.vit, info = AutoModelForImageClassification.from_pretrained(vit_dir, local_files_only=True, output_loading_info=True)
        if any(info.get(k) for k in ['missing_keys', 'unexpected_keys', 'mismatched_keys', 'error_msgs']):
            raise RuntimeError(f'Invalid ViT checkpoint: {info}')
        assert self.vit.classifier.out_features == len(self.vit.config.id2label) == 101
        self.processor = AutoImageProcessor.from_pretrained(vit_dir, local_files_only=True, use_fast=False)
        self.vit = self.vit.to(self.device).eval()
        self.yolo = YOLO(str(yolo_dir / 'yolov8_foodseg103.pt'))
        assert self.yolo.task == 'segment' and self.yolo.model.model[-1].nc == len(self.yolo.names) == 104
        if self.profile == 'trained':
            manifest = json.loads((self.root / 'config/foodseg_trained.json').read_bytes())
            override = os.environ.get('SMARTNUTRIFIT_YOLO_MODEL')
            checkpoint = Path(override).resolve() if override else self.root / manifest['checkpoint']
            if not checkpoint.is_file():
                raise FileNotFoundError(checkpoint)
            expected_names = {int(k): v for k, v in manifest['names'].items()}
            actual_hash = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
            if not override and actual_hash != manifest['sha256']:
                raise RuntimeError('Trained checkpoint integrity mismatch.')
            if self.yolo.names != expected_names:
                raise RuntimeError('Trained manifest taxonomy differs from the original model.')
            self.yolo = YOLO(str(checkpoint))
            if self.yolo.task != 'segment' or self.yolo.names != expected_names or self.yolo.model.model[-1].nc != 104:
                raise RuntimeError('Trained checkpoint taxonomy mismatch.')
            if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != actual_hash:
                raise RuntimeError('Selected YOLO checkpoint changed while loading.')
            self.provenance['yolo'] = dict(checkpoint=str(checkpoint.resolve()),
                                          sha256=actual_hash, profile='trained', selected_by_cli=bool(override))


    def predict(self, image_path, output_dir, detection_conf=0.25, ingredient_review=0.5, dish_review=0.6, dish_margin=0.15, *, find_alternatives=False, multiscale=False, compose_pizza=False):
        """Write a new result directory; never overwrite an existing directory.

        Scores and thresholds are uncalibrated. No flag does not mean a correct prediction.
        Binary masks are authoritative; polygons may simplify holes/disconnected regions.
        """
        if self.profile == 'trained':
            detection_conf = .10
            multiscale = False
        output = Path(output_dir).resolve()
        if output.exists():
            raise FileExistsError(output)
        source = Path(image_path).resolve()
        if not source.is_file():
            raise FileNotFoundError(source)
        for value in [detection_conf, ingredient_review, dish_review, dish_margin]:
            if not 0 <= value <= 1:
                raise ValueError('Thresholds must be in [0, 1]')
        with Image.open(source) as opened:
            image = opened.convert('RGB')
        inputs = {k: v.to(self.device) for k, v in self.processor(images=image, return_tensors='pt').items()}
        with torch.inference_mode():
            probs = self.vit(**inputs).logits.softmax(-1)[0].cpu().numpy()
        ranked = sorted([dict(class_id=int(i), name=name, score=float(probs[i])) for i, name in self.vit.config.id2label.items()], key=lambda x: x['score'], reverse=True)
        dish_flags = []
        if ranked[0]['score'] < dish_review:
            dish_flags.append('low_top1_score')
        margin = ranked[0]['score'] - ranked[1]['score']
        if margin < dish_margin:
            dish_flags.append('small_top1_top2_margin')
        pixels = np.array(image)[..., ::-1].copy()
        resolution = 960 if self.profile == "trained" else 640
        options = dict(device=str(self.device), imgsz=resolution, retina_masks=True, verbose=False)
        result = self.yolo.predict(pixels, conf=detection_conf, **options)[0]
        actual_device = str(next(self.yolo.predictor.model.model.parameters()).device)
        def detections(prediction, resolution):
            if prediction.masks is None:
                return []
            arrays = prediction.masks.data.cpu().numpy() > .5
            boxes = prediction.boxes.data.cpu().tolist()
            return [(dict(class_id=int(box[-1]), name=prediction.names[int(box[-1])],
                          score=box[-2], box_xyxy=box[:4], mask_area_pixels=int(mask.sum()),
                          polygon_xy=polygon.tolist(), resolution=resolution), mask)
                    for box, mask, polygon in zip(boxes, arrays, prediction.masks.xy, strict=True)]

        selected = detections(result, resolution)
        postprocessing = dict(mode='legacy')
        if self.profile == 'trained':
            for index, (row, _) in enumerate(selected):
                row.update(source_detection_id=index, source_detection_ids=[index])
            raw_instances = [dict(row) for row, _ in selected]
            classes = [row['class_id'] for row, _ in selected]
            scores = [row['score'] for row, _ in selected]
            arrays = np.stack([mask for _, mask in selected]) if selected else np.empty((0, image.height, image.width), dtype=bool)
            retained, suppressions = apply_postprocessing(classes, result.names, scores, arrays)
            selected = [selected[index] for index in retained]
            postprocessing = dict(mode='combined-crossclass', mask_iou=.80, ios=.90,
                                  before_count=len(raw_instances), after_count=len(selected),
                                  raw_instances=raw_instances, retained_ids=retained, suppressions=suppressions)

        decisions = []
        candidates = None
        if self.profile == "trained":
            candidates = result
        elif multiscale or find_alternatives and selected:
            candidates = self.yolo.predict(pixels, conf=.10, **options)[0]
        if multiscale:
            auxiliary = detections(candidates, 640)
            for size in (960, 1280):
                extra = self.yolo.predict(pixels, conf=.25, **{**options, 'imgsz': size})[0]
                auxiliary.extend(detections(extra, size))
            selected, decisions = fuse(selected, auxiliary)
        if compose_pizza:
            def classify_crop(box):
                crop = image.crop(tuple(round(value) for value in box))
                inputs = self.processor(images=crop, return_tensors='pt')
                with torch.inference_mode():
                    scores = self.vit(**{key: value.to(self.device) for key, value in inputs.items()})
                    scores = scores.logits.softmax(-1)[0]
                values, indices = scores.topk(2)
                return [dict(name=self.vit.config.id2label[i], score=value)
                        for i, value in zip(indices.tolist(), values.tolist(), strict=True)]

            selected, composite = group_pizza(selected, ranked, result.names, classify_crop)
            if composite:
                decisions.append(composite)
        instances, masks = [], []
        for i, (row, mask) in enumerate(selected):
            instances.append(dict(row, id=row.get('source_detection_id', i), mask_file=f'mask_{i:03d}.png',
                                  mask_shape=list(mask.shape), uncertainty_reasons=
                                  ['low_detection_score'] if row['score'] < ingredient_review else []))
            masks.append(mask)
        for i in range(len(instances)):
            for j in range(i):
                if instances[i]['class_id'] == instances[j]['class_id']:
                    union = np.logical_or(masks[i], masks[j]).sum()
                    iou = float(np.logical_and(masks[i], masks[j]).sum() / union) if union else 0
                    if iou > 0.5:
                        for k in [i, j]:
                            if 'possible_duplicate_mask' not in instances[k]['uncertainty_reasons']:
                                instances[k]['uncertainty_reasons'].append('possible_duplicate_mask')
        output = Path(output_dir).resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.mkdir(exist_ok=False)
        for item, mask in zip(instances, masks):
            Image.fromarray(mask.astype('uint8') * 255).save(output / item['mask_file'])
        preview = result.plot() if not (multiscale or compose_pizza or self.profile == 'trained') else pixels.copy()
        if multiscale or compose_pizza or self.profile == 'trained':
            for row, mask in selected:
                contours, _ = cv2.findContours(mask.astype('uint8'), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                cv2.drawContours(preview, contours, -1, (0, 220, 255), 2)
                x, y = map(int, row['box_xyxy'][:2])
                cv2.putText(preview, row['name'], (x, max(15, y)), cv2.FONT_HERSHEY_SIMPLEX,
                            .6, (0, 220, 255), 2)
        annotated = Image.fromarray(preview[..., ::-1])
        # Footer keeps global classification distinct from the region labels.
        canvas = Image.new('RGB', (max(1000, image.width), image.height + 100), 'white')
        canvas.paste(annotated, (0, 0))
        draw = ImageDraw.Draw(canvas)
        draw.text((10, image.height + 10), f"Global dish hypothesis: {ranked[0]['name']} | softmax {ranked[0]['score']:.4f}", fill='black')
        draw.text((10, image.height + 35), 'Dish review flags: ' + (', '.join(dish_flags) or 'none (does not guarantee correctness)'), fill='black')
        draw.text((10, image.height + 60), 'Region labels are independent YOLO predictions. Hidden ingredients are not inferred.', fill='black')
        canvas.save(output / 'annotated.png')
        alternatives = {}
        if find_alternatives and instances and candidates is not None and candidates.masks is not None:
            alternatives = match_alternatives(
                instances, masks, candidates.boxes, candidates.masks.data.cpu().numpy() > .5, result.names)
        payload = dict(schema_version='1.0', image=dict(path=str(source), sha256=hashlib.sha256(source.read_bytes()).hexdigest(), width=image.width, height=image.height),
            execution=dict(vit_device=str(next(self.vit.parameters()).device), yolo_device=actual_device, torch=torch.__version__, gpu=torch.cuda.get_device_name(self.device) if self.device.type == 'cuda' else None),
            models=self.provenance,
            global_dish=dict(proposal=ranked[0], top5=ranked[:5], all_predictions=ranked, margin=margin, uncertainty_reasons=dish_flags, vocabulary='Food-101 closed set'),
            visible_ingredients=dict(instances=instances, postprocessing=postprocessing, multiscale=multiscale, fusion_decisions=decisions, alternatives=alternatives, portions=group_portions(instances, result.names), class_names=result.names, detection_threshold=detection_conf),
            uncertainty=dict(heuristic=True, thresholds=dict(dish_score=dish_review, dish_margin=dish_margin, ingredient_score=ingredient_review, duplicate_mask_iou=0.5),
                dish_flagged=bool(dish_flags), flagged_instance_ids=[x['id'] for x in instances if x['uncertainty_reasons']], manual_review_recommended=True,
                limitations=['High-score errors are possible; absence of a flag does not imply correctness.', 'Missing ingredients cannot be reliably identified without reference annotations.', 'No dish-to-ingredient inference; no nutritional estimation.']),
            artifacts=dict(annotated_image='annotated.png', masks=[x['mask_file'] for x in instances]))
        (output / 'predictions.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
        return payload




def match_alternatives(instances, masks, candidate_boxes, candidate_masks, names):
    """Keep a secondary label only where two individual masks agree spatially."""
    matches = {}
    for box, candidate in zip(candidate_boxes, candidate_masks, strict=True):
        class_id = int(box.cls.item())
        score = float(box.conf.item())
        candidate_area = np.count_nonzero(candidate)
        for instance, mask in zip(instances, masks, strict=True):
            if instance.get('composite') or class_id == instance['class_id']:
                continue
            intersection = np.count_nonzero(candidate & mask)
            area = instance['mask_area_pixels']
            if not intersection:
                continue
            iou = intersection / (area + candidate_area - intersection)
            coverage = intersection / max(area, candidate_area)
            if iou < .75 or coverage < .85:
                continue
            key = f"portion-{instance['class_id']}"
            by_class = matches.setdefault(key, {})
            previous = by_class.get(class_id)
            if previous is None or score > previous['score']:
                by_class[class_id] = dict(class_id=class_id, name=names[class_id], score=score,
                                          primary_score=instance['score'], instance_id=instance['id'],
                                          iou=iou, coverage=coverage)
    return {key: sorted(options.values(), key=lambda item: -item['score'])
            for key, options in matches.items()}


def confirms_pizza(ranked):
    return (ranked[0]['name'] == 'pizza' and ranked[0]['score'] >= .95
            and ranked[0]['score'] - ranked[1]['score'] >= .50)


def group_pizza(selected, ranked, names, classify_crop=None):
    """Use the dish classifier and spatial containment to compose one pizza."""
    dish = ranked[0]
    if not confirms_pizza(ranked):
        return selected, None
    bases = [i for i, (row, _) in enumerate(selected) if row['name'] in ('pizza', 'pie')]
    crop_ranked = None
    if len(bases) == 1:
        base = bases[0]
    elif not bases and classify_crop and selected:
        sizes = [np.count_nonzero(mask) for _, mask in selected]
        base = int(np.argmax(sizes))
        covered = np.count_nonzero(np.logical_or.reduce([mask for _, mask in selected]))
        if not covered or sizes[base] < .70 * covered:
            return selected, None
        crop_ranked = classify_crop(selected[base][0]['box_xyxy'])
        if not confirms_pizza(crop_ranked):
            return selected, None
    else:
        return selected, None
    row, mask = selected[base]
    pixels = cv2.findNonZero(mask.astype('uint8'))
    if pixels is None or len(pixels) < 3:
        return selected, None
    hull = cv2.convexHull(pixels)
    envelope = cv2.fillConvexPoly(np.zeros(mask.shape, 'uint8'), hull, 1).astype(bool)
    if envelope.sum() > 1.6 * mask.sum():
        return selected, None
    vegetable_toppings = {
        'tomato', 'pepper', 'king oyster mushroom', 'shiitake',
        'enoki mushroom', 'oyster mushroom', 'white button mushroom',
    }
    contours, _ = cv2.findContours(mask.astype('uint8'), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filled = cv2.drawContours(np.zeros(mask.shape, 'uint8'), contours, -1, 1, cv2.FILLED).astype(bool)
    base_area = np.count_nonzero(mask)
    tight_envelope = np.count_nonzero(envelope) <= 1.15 * base_area
    toppings = []
    for i, (other, part) in enumerate(selected):
        name = other['name']
        area = np.count_nonzero(part)
        if i == base or not 0 < area < base_area:
            continue
        envelope_fraction = np.count_nonzero(part & envelope) / area
        if name in ('sausage', 'cheese butter', 'cilantro mint'):
            belongs = envelope_fraction >= .98
        elif name in vegetable_toppings:
            coverage = np.count_nonzero(part & mask) / area
            belongs = (coverage >= .98 or np.count_nonzero(part & filled) >= .98 * area
                       or (tight_envelope and coverage >= .65 and envelope_fraction >= .98))
        else:
            continue
        if belongs:
            toppings.append(i)
    if row['name'] == 'pie' and not toppings:
        return selected, None
    members = {base, *toppings}
    union = np.logical_or.reduce([selected[i][1] for i in sorted(members)])
    points = cv2.findNonZero(union.astype('uint8')).reshape(-1, 2)
    x, y, width, height = cv2.boundingRect(points)
    contours, _ = cv2.findContours(union.astype('uint8'), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    pizza = dict(row, class_id=next(i for i, name in names.items() if name == 'pizza'),
                 name='pizza', composite=True, mask_area_pixels=int(union.sum()),
                 box_xyxy=[x, y, x + width, y + height],
                 polygon_xy=max(contours, key=cv2.contourArea).reshape(-1, 2).tolist())
    if any('source_detection_ids' in selected[i][0] for i in members):
        pizza['source_detection_ids'] = sorted({identifier for i in members
            for identifier in selected[i][0].get('source_detection_ids', [])})
    background = []
    if crop_ranked is not None:
        image_height, image_width = mask.shape
        for i, (other, part) in enumerate(selected):
            if i in members or other['name'] != 'cilantro mint' or other['score'] >= .35:
                continue
            x0, y0, x1, y1 = other['box_xyxy']
            if (min(x0, y0, image_width-x1, image_height-y1) <= 3
                    and part.sum() < .07 * mask.sum() and not np.any(part & envelope)):
                background.append(i)
    decision = dict(action='compose_pizza', dish_score=dish['score'], crop_ranking=crop_ranked,
                    excluded_edge_herbs=[selected[i][0] for i in background],
                    members=[selected[i][0] for i in sorted(members)])
    return [(pizza, union) if i == base else item for i, item in enumerate(selected)
            if i not in toppings and i not in background], decision
