"""Local segmentation only: no weight or nutritional estimation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
ROOT = Path(__file__).resolve().parent
os.environ.setdefault('YOLO_CONFIG_DIR', str(ROOT / 'config'))
import cv2
import numpy as np
import torch
import ultralytics
from ultralytics import YOLO

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image', type=Path, required=True)
    p.add_argument('--model', type=Path, default=ROOT / 'best.pt')
    p.add_argument('--output', type=Path, default=ROOT / 'results' / 'test')
    p.add_argument('--conf', type=float, default=0.25)
    p.add_argument('--imgsz', type=int, default=640)
    p.add_argument('--device', default='0', help='CUDA index, or cpu')
    a = p.parse_args()
    if not a.image.is_file() or not a.model.is_file():
        p.error('Image or local model missing')
    if not 0 < a.conf < 1:
        p.error('Confidence must be between 0 and 1')
    a.output.mkdir(parents=True, exist_ok=True)
    model = YOLO(str(a.model))
    head = model.model.model[-1]
    if model.task != 'segment':
        raise RuntimeError(f'Expected segmentation, found {model.task}')
    r = model.predict(str(a.image.resolve()), device=a.device, conf=a.conf,
                      imgsz=a.imgsz, retina_masks=True, save=False, verbose=True)[0]
    actual_device = str(next(model.predictor.model.model.parameters()).device)
    r.save(filename=str(a.output / 'annotated.jpg'))
    detections = []
    for i, box in enumerate(r.boxes):
        cid = int(box.cls.item())
        item = dict(id=i, class_id=cid, name=r.names[cid],
                    confidence=float(box.conf.item()), box_xyxy=box.xyxy[0].cpu().tolist())
        if r.masks is not None:
            mask = (r.masks.data[i].cpu().numpy() > 0.5).astype(np.uint8) * 255
            filename = f'mask_{i:02d}.png'
            if not cv2.imwrite(str(a.output / filename), mask):
                raise OSError('Mask write failed')
            item.update(mask_file=filename, mask_area_pixels=int(np.count_nonzero(mask)),
                        polygon_xy=r.masks.xy[i].tolist())
        detections.append(item)
        print(f"#{i}: {item['name']} confidence={item['confidence']:.6f} box={item['box_xyxy']}")
    payload = dict(image=str(a.image.resolve()), image_shape=list(r.orig_shape),
        model=str(a.model.resolve()), model_sha256=hashlib.sha256(a.model.read_bytes()).hexdigest(),
        task=model.task, head=type(head).__name__, head_nc=head.nc, classes=model.names,
        torch=torch.__version__, ultralytics=ultralytics.__version__,
        cuda_available=torch.cuda.is_available(), execution_device=actual_device,
        gpu=torch.cuda.get_device_name(0) if actual_device.startswith('cuda') else None,
        confidence_threshold=a.conf, imgsz=a.imgsz, speed_ms=r.speed, detections=detections)
    (a.output / 'predictions.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'Execution device: {actual_device}; head.nc={head.nc}; classes={model.names}')
    print(f'Results: {a.output.resolve()}')

if __name__ == '__main__':
    main()
