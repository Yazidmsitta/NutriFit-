"""Offline comparison of two local food taxonomies on individual masks."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import tempfile

import numpy as np
import torch
from PIL import Image, ImageOps

from recognize_food import CustomHead, timm, transforms, YOLO
from smartnutrifit.recognition import RecognitionPipeline

ROOT = Path(__file__).resolve().parent


def crops(rgb, mask):
    y, x = np.nonzero(mask)
    box = [int(x.min()), int(y.min()), int(x.max()) + 1, int(y.max()) + 1]
    x0, y0, x1, y1 = box
    rectangle = rgb[y0:y1, x0:x1]
    masked = np.where(mask[y0:y1, x0:x1, None], rectangle, [124, 116, 104]).astype('uint8')
    return box, (rectangle, masked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('images', type=Path, nargs='+')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    pipeline = RecognitionPipeline(device='cuda:0', root=ROOT)
    generic = YOLO(str(ROOT / 'best.pt'))
    weights = ROOT / 'models/convnext_food75/checkpoint.pth.tar'
    digest = hashlib.sha256(weights.read_bytes()).hexdigest()
    manifest = json.loads(weights.with_name('manifest.json').read_bytes())
    assert digest == next(f['sha256'] for f in manifest['files'] if f['name'] == weights.name)
    checkpoint = torch.load(weights, map_location='cpu', weights_only=True)
    labels = checkpoint['ingredient_list']
    assert len(set(labels)) == len(labels) == 75
    assert checkpoint['ingredient_to_idx'] == {name: i for i, name in enumerate(labels)}
    classifier = timm.create_model('convnext_tiny', pretrained=False)
    classifier.head = CustomHead(classifier.head.fc.in_features, len(labels))
    classifier.load_state_dict(checkpoint['model_state_dict'], strict=True)
    del checkpoint
    classifier.to('cuda:0').eval()
    transform = transforms.Compose([transforms.Resize((640, 640)), transforms.ToTensor(),
                                    transforms.Normalize([.485, .456, .406], [.229, .224, .225])])
    canonical = {name: name for name in labels}
    canonical.update({'noodles': 'noodle', 'French beans': 'beans', 'green beans': 'beans'})
    mapping = {i: {'yolo': n, 'convnext': canonical.get(n),
                   'relation': 'exact' if n in labels else 'alias' if n == 'noodles' else
                   'broader' if n in canonical else 'unmapped'}
               for i, n in pipeline.yolo.names.items()}

    @torch.inference_mode()
    def classify(rgb, mask, folder, key):
        box, variants = crops(rgb, mask)
        batch = torch.stack([transform(Image.fromarray(v)) for v in variants]).to('cuda:0')
        logits = classifier(batch)
        results = {}
        for mode, array, raw, scores in zip(('rectangle', 'masked'), variants,
                                             logits.tolist(), logits.sigmoid().tolist(), strict=True):
            path = f'{key}_{mode}.png'
            Image.fromarray(array).save(folder / path)
            results[mode] = dict(crop=path, top=labels[max(range(len(labels)), key=scores.__getitem__)],
                                 logits=dict(zip(labels, raw)), scores=dict(zip(labels, scores)))
        return dict(box=box, pixels=int(mask.sum()), **results)

    counters = Counter()
    for source in args.images:
        folder = args.output / source.name
        folder.mkdir()
        image = ImageOps.exif_transpose(Image.open(source)).convert('RGB')
        rgb = np.asarray(image)
        bgr = rgb[..., ::-1].copy()
        with tempfile.TemporaryDirectory() as scratch:
            source_path = Path(scratch) / 'photo.png'
            image.save(source_path)
            result_dir = Path(scratch) / 'prediction'
            pipeline.predict(source_path, result_dir, find_alternatives=True, multiscale=True, compose_pizza=True)
            data = json.loads((result_dir / 'predictions.json').read_bytes())['visible_ingredients']
            entries = [(row, np.asarray(Image.open(result_dir / row['mask_file'])) > 0)
                       for row in data['instances']]
        raw = pipeline.yolo.predict(bgr, conf=.25, imgsz=640, device='cuda:0', retina_masks=True, verbose=False)[0]
        records = []
        occupied = np.zeros(rgb.shape[:2], dtype=bool)
        for stage in ('reference_640', 'production_before_portions'):
            batch = entries
            if stage == 'reference_640':
                batch = [] if raw.masks is None else [
                    (dict(id=i, class_id=int(box[-1]), score=box[-2], resolution=640), mask)
                    for i,(box,mask) in enumerate(zip(raw.boxes.data.tolist(),raw.masks.data.cpu().numpy()>0.5,strict=True))]
            for row, mask in batch:
                key = f"{stage}_{row['id']:03d}"
                Image.fromarray(mask.astype('uint8')*255).save(folder / f'{key}_mask.png')
                relation = mapping[row['class_id']]
                item = classify(rgb, mask, folder, key)
                tops = [item[mode]['top'] for mode in ('rectangle', 'masked')]
                target = relation['convnext']
                comparable = relation['relation'] in ('exact', 'alias')
                comparison = ('not_comparable' if not comparable else 'both_agree' if tops == [target]*2
                              else 'crop_sensitive' if tops[0] != tops[1] else 'both_disagree')
                if stage == 'production_before_portions':
                    occupied |= mask
                    counters[comparison] += 1
                records.append(dict(stage=stage, id=row['id'], yolo_score=row['score'],
                                    yolo_id=row['class_id'], resolution=row.get('resolution'),
                                    mask=f'{key}_mask.png', taxonomy=relation, comparison=comparison, **item))
        proposal = generic.predict(bgr, conf=.25, imgsz=640, device='cuda:0', retina_masks=True, verbose=False)[0]
        candidates = []
        if proposal.masks is not None:
            for i,(box,mask) in enumerate(zip(proposal.boxes.data.tolist(),proposal.masks.data.cpu().numpy()>0.5,strict=True)):
                coverage = float((occupied & mask).sum()/max(1, mask.sum()))
                if coverage > .15 or mask.mean() < .01 or mask.mean() > .35:
                    continue
                key = f'candidate_{i:03d}'
                Image.fromarray(mask.astype('uint8')*255).save(folder / f'{key}_mask.png')
                candidates.append(dict(generic_score=box[-2], coverage=coverage, mask=f'{key}_mask.png',
                                       **classify(rgb, mask, folder, key)))
        payload = dict(image=str(source.resolve()), device=str(next(classifier.parameters()).device),
                       records=records, generic_candidates=candidates)
        (folder/'diagnostic.json').write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False),encoding='utf-8')
        print(source.name, len(records), 'retained', [(r['taxonomy']['yolo'],r['rectangle']['top'],r['masked']['top']) for r in records if r['stage']=='production_before_portions'],
              'candidates',[(r['rectangle']['top'],r['masked']['top'],r['box']) for r in candidates],flush=True)
    (args.output/'taxonomy.json').write_text(json.dumps(dict(mapping=mapping,convnext_labels=labels,
            convnext_sha256=digest,production_comparisons=counters,score_note='Uncalibrated independent sigmoid scores.'),indent=2),encoding='utf-8')
    print(counters)


if __name__ == '__main__':
    main()
