"""Read-only audit of FoodSeg103 images, segmentation labels and existing metrics."""
import csv
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_foodseg103 import is_simple
import numpy as np
from PIL import Image
import yaml
from ultralytics import YOLO

DATA = ROOT/'training_foodseg/foodseg103_yolo_v2'
MODEL = ROOT/'training_foodseg/runs/foodseg103_long_50epochs/weights/best.pt'
EVALUATION = ROOT/'training_foodseg/runs/evaluation_classes/segmentation_classes.csv'
OUTPUT = ROOT/'training_foodseg/runs/dataset_audit'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_csv(path, rows, fields):
    with path.open('x', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    if OUTPUT.exists():
        raise FileExistsError(f'Dossier à conserver : {OUTPUT}')
    OUTPUT.mkdir(parents=True, exist_ok=False)
    config = yaml.safe_load((DATA/'data.yaml').read_text(encoding='utf-8'))
    checkpoint_hash = digest(MODEL)
    model = YOLO(str(MODEL))
    names = dict(model.names)
    issues = []
    def issue(kind, split='', path='', detail=''):
        issues.append(dict(kind=kind, split=split, path=str(path), detail=str(detail)))
    if config.get('nc') != 104 or config.get('names') != names:
        issue('taxonomy_mismatch', detail='data.yaml et checkpoint entraîné')
    base = Path(config['path'])
    if not base.is_absolute():
        base = DATA/base
    if base.resolve() != DATA.resolve():
        issue('dataset_root_mismatch', path=base)
    counts, image_counts, pixels = Counter(), Counter(), Counter()
    total_images, total_instances = Counter(), Counter()
    hashed = defaultdict(list)
    annotation_hashed = defaultdict(list)
    areas = defaultdict(list)
    provenance = {r['relative_path']:r for r in json.loads((DATA/'provenance.json').read_bytes())['images']}
    observed = set()
    for split in ('train', 'val'):
        image_dir = base/config[split]
        label_dir = base/'labels'/split
        files = sorted(image_dir.iterdir())
        images = [p for p in files if p.suffix.lower() in ('.jpg','.png','.jpeg','.bmp','.webp')]
        for p in files:
            if p not in images:
                issue('unexpected_image_file', split, p)
        labels = list(label_dir.glob('*.txt'))
        by_stem = defaultdict(list)
        for p in images:
            by_stem[p.stem].append(p)
        for stem, group in by_stem.items():
            if len(group)>1:
                issue('ambiguous_image_stem',split,group[0],stem)
        for p in labels:
            if p.stem not in by_stem:
                issue('orphan_label',split,p)
        total_images[split] = len(images)
        for number, image in enumerate(images, 1):
            key=image.relative_to(base).as_posix()
            observed.add(key)
            record=provenance.get(key)
            hashed[digest(image)].append((split,str(image)))
            if record is None or record.get('sha256') != digest(image):
                issue('image_provenance_mismatch',split,image)
            try:
                with Image.open(image) as im:
                    im.load()
                    width,height=im.size
                    rgb=np.asarray(im.convert('RGB'))
                annotation_hashed[hashlib.sha256(str(rgb.shape).encode()+rgb.tobytes()).hexdigest()].append((split,str(image)))
            except (OSError, ValueError) as error:
                issue('unreadable_image',split,image,error)
                continue
            label=label_dir/(image.stem+'.txt')
            if not label.is_file():
                issue('missing_label',split,image)
                continue
            if record is None or record.get('label_sha256') != digest(label):
                issue('label_provenance_mismatch',split,label)
            lines=label.read_text(encoding='utf-8').splitlines()
            if not any(line.strip() for line in lines):
                issue('empty_label',split,label)
            present=set()
            signatures=set()
            for line_number,line in enumerate(lines,1):
                if not line.strip():
                    continue
                try:
                    parts=line.split()
                    cid=int(parts[0])
                    if cid not in names or str(cid)!=parts[0] or cid==0:
                        raise ValueError('invalid_class')
                    xy=np.array([float(v) for v in parts[1:]]).reshape(-1,2)
                    if len(xy)<3 or not np.isfinite(xy).all() or (xy<0).any() or (xy>1).any():
                        raise ValueError('invalid_coordinates')
                    area=abs(float(np.sum(xy[:,0]*np.roll(xy[:,1],-1)-xy[:,1]*np.roll(xy[:,0],-1))))/2
                    if area<1e-9:
                        raise ValueError('degenerate_polygon')
                    if not is_simple(xy):
                        raise ValueError('invalid_polygon_geometry')
                    signature=(cid,tuple(sorted(map(tuple,xy))))
                    if signature in signatures:
                        issue('duplicate_polygon',split,label,line_number)
                    signatures.add(signature)
                    counts[split,cid]+=1
                    total_instances[split]+=1
                    present.add(cid)
                    areas[split,cid].append(area)
                    if area*width*height<16:
                        issue('tiny_polygon_under_16_pixels',split,label,f'line {line_number}, class {cid}, area {area*width*height:.2f}')
                except (ValueError,IndexError) as error:
                    issue('invalid_annotation',split,label,f'line {line_number}: {error}')
            for cid in present:
                image_counts[split,cid]+=1
            if number%500==0:
                print(split,number,'/',len(images),flush=True)
    for key in set(provenance)-observed:
        issue('provenance_without_image',path=key)
    for kind, groups in [('exact_file_duplicate_cross_split',hashed),('exact_pixel_duplicate_cross_split',annotation_hashed)]:
        for sha, files in groups.items():
            if len({split for split,_ in files})>1:
                issue(kind,detail=json.dumps(dict(sha256=sha,files=files)))
    with EVALUATION.open(encoding='utf-8-sig',newline='') as stream:
        evaluated={int(r['class_id']):r for r in csv.DictReader(stream)}
    rows=[]
    for cid,name in sorted(names.items()):
        entry=dict(class_id=cid,name=name)
        for split in ('train','val'):
            entry[split+'_instances']=counts[split,cid]
            entry[split+'_images']=image_counts[split,cid]
            entry[split+'_image_percent']=100*image_counts[split,cid]/max(1,total_images[split])
            entry[split+'_instance_percent']=100*counts[split,cid]/max(1,total_instances[split])
            entry[split+'_median_area_percent']=100*float(np.median(areas[split,cid])) if areas[split,cid] else None
        entry['val_to_train_image_prevalence_ratio']=(entry['val_image_percent']/entry['train_image_percent'] if entry['train_image_percent'] else None)
        entry['sparse_train_under_50_images']=image_counts['train',cid]<50 and cid!=0
        entry['total_images']=image_counts['train',cid]+image_counts['val',cid]
        entry['total_instances']=counts['train',cid]+counts['val',cid]
        entry['total_image_percent']=100*entry['total_images']/max(1,sum(total_images.values()))
        entry['total_instance_percent']=100*entry['total_instances']/max(1,sum(total_instances.values()))
        metric=evaluated.get(cid,{})
        for key in ('precision','recall','map50','map50_95'):
            entry[key]=float(metric[key]) if metric.get(key) else None
        if metric and int(metric['validation_instances'])!=counts['val',cid]:
            issue('evaluation_instance_count_mismatch',detail=f'class {cid}')
        if metric and int(metric['validation_images'])!=image_counts['val',cid]:
            issue('evaluation_image_count_mismatch',detail=f'class {cid}')
        rows.append(entry)
    write_csv(OUTPUT/'classes_distribution.csv',rows,list(rows[0]))
    write_csv(OUTPUT/'dataset_issues.csv',issues,['kind','split','path','detail'])
    valid=[r for r in rows if r['map50_95'] is not None]
    correlation=float(np.corrcoef(np.log1p([r['train_images'] for r in valid]),[r['map50_95'] for r in valid])[0,1])
    issue_counts=Counter(i['kind'] for i in issues)
    low=[r for r in rows if r['sparse_train_under_50_images']]
    absent={s:[r['name'] for r in rows if r['class_id'] and r[s+'_images']==0] for s in ('train','val')}
    report=['# Audit du dataset FoodSeg103 v2','',
        f'{total_images["train"]} images train et {total_images["val"]} images val. {total_instances["train"]} polygones train et {total_instances["val"]} polygones val.',
        '',f'Empreinte du checkpoint entraîné {checkpoint_hash}.',
        '',f'Anomalies et avertissements relevés {dict(issue_counts)}. Un très petit polygone est un avertissement, et peut correspondre à une annotation correcte.',
        '',f'Classes sans image hors fond {absent}.',
        '',f'{len(low)} classes ont moins de 50 images train. Ce seuil est descriptif et ne garantit pas une performance.',
        '', '| Classe | Images train | Instances train | Images val | Instances val | P | R | AP50 | AP50–95 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        if r['name'] in ('egg','avocado','steak','pie'):
            report.append('| '+ ' | '.join(str(r[k]) for k in ('name','train_images','train_instances','val_images','val_instances','precision','recall','map50','map50_95'))+' |')
    report+=['','## Répartition et performances','',
        f'Corrélation de Pearson entre log(1 + nombre d’images train) et AP50–95 des masques sur les {len(valid)} classes évaluables, r = {correlation:.3f}. Cette association descriptive ne démontre pas une cause.',
        '', 'Classes sous 50 images train, avec leurs effectifs', '',
        ', '.join(f'{r["name"]} ({r["train_images"]})' for r in low), '',
        '## Causes possibles et vérifications suivantes','',
        'Le nombre de polygones surestime la diversité lorsque plusieurs morceaux viennent de la même photo. Le nombre d’images et la variété des préparations doivent guider une collecte ciblée.',
        '', 'La validation peut être instable pour une classe avec peu d’images. Examiner les faux positifs et les portions manquées pour egg et avocado sur leurs images de validation avant de choisir des augmentations.',
        '', 'Examiner visuellement les contours et les frontières sur un échantillon stratifié, en particulier les petites surfaces. Les contrôles géométriques ne mesurent pas la justesse sémantique.',
        '', 'Le dataset v2 résulte d’une sélection après conversion de masques sémantiques. Les composantes deviennent des instances et les trous peuvent être remplis dans la tolérance de conversion. Comparer les rejets par classe aux données conservées pour quantifier ce biais.',
        '', 'Les classes comme pie peuvent regrouper des présentations très variées et se confondre avec des plats composés. Examiner la matrice de confusion existante et les images correspondantes.',
        '', 'Pour les classes rares, privilégier des repas distincts et des annotations de tous les aliments visibles. Regrouper les vues similaires dans une seule partition et conserver un test externe indépendant.',
        '', 'Cet audit contrôle les fichiers actuels et compare leurs effectifs à l’évaluation sauvegardée. Il ne réévalue pas les poids et ne vérifie pas individuellement le contenu visuel de chaque annotation. Les doublons visuels approximatifs et les identités de repas inconnues restent à examiner séparément.']
    if digest(MODEL)!=checkpoint_hash:
        raise RuntimeError('Checkpoint hash changed.')
    (OUTPUT/'RAPPORT_AUDIT.md').write_text('\n'.join(report),encoding='utf-8')
    print(json.dumps(dict(images=total_images,polygons=total_instances,issues=issue_counts,
                         absent=absent,correlation=correlation,focus=[r for r in rows if r['name'] in ('egg','avocado','steak','pie')]),ensure_ascii=False),flush=True)


if __name__=='__main__':
    main()
