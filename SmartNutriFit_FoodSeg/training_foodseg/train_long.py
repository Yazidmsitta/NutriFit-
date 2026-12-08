"""Fine-tuning FoodSeg de 50 époques avec reprise et comparaison baseline."""
import argparse
from contextlib import contextmanager
import json
import msvcrt
from pathlib import Path
import shutil
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train import CHECKPOINT, ROOT, digest, validate
import torch
from ultralytics import YOLO

DATA = ROOT / 'training_foodseg/foodseg103_yolo_v2/data.yaml'
RUN = ROOT / 'training_foodseg/runs/foodseg103_long_50epochs'
BASELINE = ROOT / 'training_foodseg/runs/foodseg103_finetune_3epochs/comparison.json'
PARAMETERS = dict(epochs=50, patience=12, optimizer='AdamW', lr0=.0001,
                  lrf=.1, freeze=10, imgsz=640, batch=2, device=0, workers=0,
                  seed=42, deterministic=True, close_mosaic=0, plots=True,
                  save=True, save_period=-1, val=True)


def write_json(path, value):
    temporary = path.with_name(path.name + '.' + uuid4().hex + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    temporary.replace(path)


@contextmanager
def exclusive_run():
    # Windows releases this byte-range lock when an interrupted process exits.
    with (RUN / '.runner.lock').open('a+b') as stream:
        if stream.tell() == 0:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise RuntimeError('Une autre exécution utilise ce dossier.') from error
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def resume_model(manifest):
    last = RUN / 'weights/last.pt'
    if not last.is_file():
        raise FileNotFoundError(f'Checkpoint de reprise absent : {last}')
    model = YOLO(str(last))
    checkpoint = model.ckpt
    epoch = checkpoint.get('epoch', -1)
    if not 0 <= epoch < PARAMETERS['epochs'] - 1 or checkpoint.get('optimizer') is None:
        raise ValueError('last.pt ne contient pas un état d’optimisation interrompu et reprenable.')
    arguments = checkpoint.get('train_args') or {}
    for key in ('epochs', 'optimizer', 'lr0', 'lrf', 'freeze', 'imgsz', 'batch', 'workers', 'seed', 'patience'):
        if arguments.get(key) != PARAMETERS[key]:
            raise ValueError(f'Paramètre de reprise différent : {key}')
    if Path(arguments.get('data', '')).resolve() != DATA.resolve():
        raise ValueError('Le checkpoint de reprise utilise un autre dataset.')
    if checkpoint['model'].names != {int(k): v for k, v in manifest['names'].items()}:
        raise ValueError('Classes du checkpoint de reprise différentes.')
    backup = RUN / 'resume_backups' / uuid4().hex
    backup.mkdir(parents=True)
    for name in ('weights/best.pt', 'weights/last.pt', 'results.csv', 'comparison.json'):
        source = RUN / name
        if source.is_file():
            target = backup / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    print(f'Reprise après l’époque enregistrée {epoch + 1}. Sauvegarde {backup}', flush=True)
    return model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume', action='store_true', help='Reprendre weights/last.pt dans le dossier de cette expérience.')
    args = parser.parse_args()
    for path in (CHECKPOINT, DATA, DATA.with_name('provenance.json'), BASELINE):
        if not path.is_file():
            raise FileNotFoundError(path)
    if RUN.exists() and not args.resume:
        raise FileExistsError(f'Expérience existante : {RUN}. Utiliser --resume après une interruption.')
    if args.resume and not RUN.is_dir():
        raise FileNotFoundError(f'Expérience à reprendre absente : {RUN}')
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA requis pour cette expérience.')
    source_hash = digest(CHECKPOINT)
    baseline_hash = digest(BASELINE)
    baseline = json.loads(BASELINE.read_bytes())
    if baseline.get('source_sha256') != source_hash:
        raise ValueError('La baseline utilise un autre checkpoint original.')
    reference = YOLO(str(CHECKPOINT))
    if reference.task != 'segment' or len(reference.names) != 104:
        raise ValueError('Un checkpoint de segmentation à 104 classes est requis.')
    print('Validation complète du dataset en cours…', flush=True)
    counts = validate(DATA.resolve(), reference.names)
    if counts != baseline.get('dataset'):
        raise ValueError('Les effectifs ou annotations diffèrent du dataset de la baseline.')
    signature = dict(source_sha256=source_hash, data_sha256=digest(DATA),
                     provenance_sha256=digest(DATA.with_name('provenance.json')),
                     baseline_sha256=baseline_hash, parameters=PARAMETERS,
                     names=reference.names, dataset=counts)
    # JSON keys are normalised to strings to compare with the saved manifest.
    signature = json.loads(json.dumps(signature))
    if not args.resume:
        RUN.mkdir(parents=True, exist_ok=False)
    with exclusive_run():
        manifest_path = RUN / 'experiment.json'
        if args.resume:
            manifest = json.loads(manifest_path.read_bytes())
            if manifest != signature:
                raise ValueError('Les poids sources, données, baseline ou paramètres ont changé depuis le démarrage.')
            candidate = resume_model(manifest)
        else:
            write_json(manifest_path, signature)
            candidate = reference
        options = dict(data=str(DATA.resolve()), project=str(RUN.parent.resolve()),
                       name=RUN.name, exist_ok=True, **PARAMETERS)
        try:
            if args.resume:
                candidate.train(resume=str(RUN / 'weights/last.pt'), **options)
            else:
                candidate.train(**options)
            if Path(candidate.trainer.save_dir).resolve() != RUN.resolve():
                raise RuntimeError('Ultralytics a utilisé un dossier inattendu.')
            best = RUN / 'weights/best.pt'
            for path in (best, RUN / 'weights/last.pt', RUN / 'results.csv'):
                if not path.is_file():
                    raise FileNotFoundError(path)
            evaluation = YOLO(str(best)).val(
                data=str(DATA.resolve()), device=0, imgsz=640, batch=2, workers=0,
                seed=42, deterministic=True, plots=True,
                project=str(RUN.resolve()), name='best_validation_' + uuid4().hex[:8])
            current = {key: float(value) for key, value in evaluation.results_dict.items()}
            original = baseline['baseline']['summary']
            comparison = dict(
                source_sha256=source_hash, best=str(best), baseline_file=str(BASELINE),
                baseline=original, candidate=current,
                delta={key: current[key] - float(original[key]) for key in current if key in original},
                dataset=counts,
                comparability_note='Effectifs et checkpoint source identiques. La baseline historique ne fournit pas d’empreinte de son dataset.',
                source_unchanged=digest(CHECKPOINT) == source_hash)
            if (RUN / 'comparison.json').exists():
                shutil.copy2(RUN / 'comparison.json', RUN / ('comparison.previous_' + uuid4().hex + '.json'))
            write_json(RUN / 'comparison.json', comparison)
            print(json.dumps(comparison, ensure_ascii=False, indent=2), flush=True)
        finally:
            if digest(CHECKPOINT) != source_hash:
                raise RuntimeError('Empreinte du checkpoint original modifiée.')


if __name__ == '__main__':
    main()
