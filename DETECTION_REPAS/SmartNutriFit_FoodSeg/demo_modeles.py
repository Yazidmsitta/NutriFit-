"""Démonstration locale des checkpoints, sans entraînement ni export durable."""
import argparse
import json
from pathlib import Path
import tempfile
from time import perf_counter

from PIL import Image
import numpy as np
import torch

from diagnose_convnext import crops
from recognize_food import CustomHead, timm, transforms
from smartnutrifit.food_mass import FoodMass
from smartnutrifit.recognition import RecognitionPipeline

ROOT = Path(__file__).resolve().parent


def measure(operation):
    torch.cuda.synchronize()
    start = perf_counter()
    value = operation()
    torch.cuda.synchronize()
    return value, (perf_counter() - start) * 1000


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', nargs='?', type=Path, default=ROOT / 'images/test7.png')
    args = parser.parse_args()
    if not torch.cuda.is_available():
        parser.error('CUDA indisponible.')
    print(f'CUDA · {torch.cuda.get_device_name(0)} · PyTorch {torch.__version__}')
    pipeline = RecognitionPipeline(device='cuda:0', root=ROOT)
    yolo = pipeline.yolo
    print(f'YOLO · {yolo.ckpt_path} · {Path(yolo.model.yaml["yaml_file"]).name} · {type(yolo.model.model[-1]).__name__} · {len(yolo.names)} classes')
    print('YOLO métadonnées auteur', {k: yolo.ckpt.get(k) for k in ('epoch','best_fitness','train_metrics','version')})
    print(f'ViT · {ROOT / "models/dish_vit_food101/pytorch_model.bin"} · {pipeline.vit.config.model_type} · {pipeline.vit.config.num_labels} classes')
    print('Manifestes vérifiés', json.dumps(pipeline.provenance))
    food_root = ROOT.parent / 'FoodCNN-main'
    mass = FoodMass(food_root, 'cuda:0')
    print(f'FoodCNN · {food_root / "best_finetuned_combined_model.pth"} · {type(mass.model).__name__} · 1 sortie en grammes')
    weight_path = ROOT / 'models/convnext_food75/checkpoint.pth.tar'
    state = torch.load(weight_path, map_location='cpu', weights_only=True)
    labels = state['ingredient_list']
    classifier = timm.create_model('convnext_tiny', pretrained=False)
    classifier.head = CustomHead(classifier.head.fc.in_features, len(labels))
    classifier.load_state_dict(state['model_state_dict'], strict=True)
    classifier.to('cuda:0').eval()
    print(f'ConvNeXt · {weight_path} · Tiny avec CBAM et GeM · {len(labels)} sorties multilabel')
    print('ConvNeXt métadonnées auteur', {k: state.get(k) for k in ('epoch','best_val_f1','best_val_loss','mAP')})
    del state
    with Image.open(args.image) as source:
        image = source.convert('RGB')
    rgb = np.asarray(image)
    bgr = rgb[..., ::-1].copy()
    print(f'Photo · {args.image.resolve()} · {image.width} × {image.height}')
    transform = transforms.Compose([transforms.Resize((640, 640)), transforms.ToTensor(),
                                    transforms.Normalize([.485, .456, .406], [.229, .224, .225])])
    with torch.inference_mode(), tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / 'prediction'
        _, pipeline_ms = measure(lambda: pipeline.predict(args.image, output, multiscale=True, compose_pizza=True))
        data = json.loads((output / 'predictions.json').read_bytes())
        print(f'Pipeline YOLO multirésolution + ViT + fichiers temporaires · {pipeline_ms:.1f} ms')
        inputs = pipeline.processor(images=image, return_tensors='pt').to('cuda:0')
        dish, elapsed = measure(lambda: pipeline.vit(**inputs).logits.softmax(-1)[0])
        idx = int(dish.argmax())
        print(f'ViT direct · {pipeline.vit.config.id2label[idx]} · score {dish[idx]:.4f} · {elapsed:.1f} ms')
        raw, elapsed = measure(lambda: yolo.predict(bgr, conf=.25, imgsz=640, device='cuda:0', retina_masks=True, verbose=False)[0])
        print(f'YOLO direct 640 · {len(raw.boxes)} masques · {elapsed:.1f} ms')
        estimate, elapsed = measure(lambda: mass.predict(image))
        print(f'FoodCNN · {estimate["grams"]:.2f} g estimés · {elapsed:.1f} ms')
        for row in data['visible_ingredients']['instances']:
            with Image.open(output / row['mask_file']) as source:
                mask = np.asarray(source) > 0
            _, (rectangle, masked) = crops(rgb, mask)
            batch = torch.stack([transform(Image.fromarray(crop)) for crop in (rectangle, masked)]).to('cuda:0')
            values, elapsed = measure(lambda: classifier(batch).sigmoid())
            top = [(labels[int(item.argmax())], round(float(item.max()), 4)) for item in values]
            print(f'Région {row["id"]} · YOLO {row["name"]} ({row["score"]:.4f}) · ConvNeXt rectangle / masqué {top} · {elapsed:.1f} ms')
    print('Scores non calibrés. Chronométrage de cette exécution, avec des périmètres différents selon les lignes.')


if __name__ == '__main__':
    main()
