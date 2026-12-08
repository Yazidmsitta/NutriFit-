"""Local polygon review and YOLO label verification for Smart NutriFit."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import shutil
import uuid
from smartnutrifit.portions import group_portions
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parent
WORK = ROOT / 'annotation_work_105'
MANIFEST = json.loads((WORK / 'manifest.json').read_bytes())
PHOTOS = MANIFEST['photos']
CLASSES = MANIFEST['classes']


def validate_polygon(class_id, points):
    if type(class_id) is not int or class_id == 0 or str(class_id) not in CLASSES:
        raise ValueError('Classe invalide. L’ID 0 est réservé au fond.')
    if not isinstance(points, list) or not 3 <= len(points) <= 2000:
        raise ValueError('Un contour doit avoir de 3 à 2 000 sommets.')
    vertices = []
    for point in points:
        if not isinstance(point, list) or len(point) != 2:
            raise ValueError('Sommet invalide.')
        if any(type(v) not in (float, int) or not math.isfinite(v) or not 0 <= v <= 1 for v in point):
            raise ValueError('Coordonnées attendues entre 0 et 1.')
        vertices.append(tuple(round(v, 8) for v in point))
    if len(set(vertices)) != len(vertices):
        raise ValueError('Sommets en double. Le dernier sommet ne doit pas répéter le premier.')
    edges = list(zip(vertices, vertices[1:] + vertices[:1]))
    area = abs(sum(a[0]*b[1] - b[0]*a[1] for a,b in edges)) / 2
    if area < 1e-9:
        raise ValueError('Contour sans surface exploitable.')

    def orientation(a, b, c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

    for i, (a,b) in enumerate(edges):
        for j in range(i+2, len(edges)):
            if i == 0 and j == len(edges)-1:
                continue
            c,d = edges[j]
            if (max(a[0],b[0]) < min(c[0],d[0]) or max(c[0],d[0]) < min(a[0],b[0])
                    or max(a[1],b[1]) < min(c[1],d[1]) or max(c[1],d[1]) < min(a[1],b[1])):
                continue
            if orientation(a,b,c)*orientation(a,b,d) <= 0 and orientation(c,d,a)*orientation(c,d,b) <= 0:
                raise ValueError('Contour auto-intersecté.')
    return vertices


def encode_labels(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise ValueError('Entre 1 et 100 régions sont requises.')
    seen = set()
    lines = []
    for row in rows:
        class_id = row['class_id']
        points = validate_polygon(class_id, row['points'])
        signature = frozenset(points)
        if signature in seen:
            raise ValueError('Deux contours identiques.')
        seen.add(signature)
        coordinates = ' '.join(f'{v:.8f}' for point in points for v in point)
        lines.append(f'{class_id} {coordinates}')
    return '\n'.join(lines) + '\n'


def verify_dataset():
    from PIL import Image
    import yaml

    root = WORK / 'dataset'
    config = yaml.safe_load((root / 'data.yaml').read_text(encoding='utf-8'))
    if config.get('nc') != len(CLASSES) or {str(k):v for k,v in config['names'].items()} != CLASSES:
        raise ValueError('data.yaml ne correspond pas au vocabulaire actif.')
    if Path(config['path']).resolve() != root.resolve():
        raise ValueError('Chemin dataset inattendu.')
    seen = set()
    held_out = {photo['sha256'] for photo in PHOTOS.values()}
    for split in ('train', 'val'):
        if config[split] != f'images/{split}':
            raise ValueError(f'Chemin de split invalide : {split}')
        images = list((root / 'images' / split).iterdir())
        labels = list((root / 'labels' / split).glob('*.txt'))
        if not images:
            raise ValueError(f'Split {split} vide.')
        if len({p.stem for p in images}) != len(images) or {p.stem for p in images} != {p.stem for p in labels}:
            raise ValueError(f'Paires image/label manquantes ou ambiguës : {split}')
        for image in images:
            if image.suffix.lower() not in {'.png', '.jpg', '.jpeg'}:
                raise ValueError(f'Format image inattendu : {image}')
            digest = hashlib.sha256(image.read_bytes()).hexdigest()
            if digest in held_out or digest in seen:
                raise ValueError(f'Photo de régression réservée ou doublon exact : {image}')
            seen.add(digest)
            with Image.open(image) as opened:
                opened.verify()
            label = root / 'labels' / split / f'{image.stem}.txt'
            rows = []
            for line in label.read_text(encoding='utf-8').splitlines():
                cid, *coords = line.split()
                if len(coords) % 2:
                    raise ValueError(f'Coordonnées impaires : {label}')
                rows.append(dict(class_id=int(cid), points=[[float(coords[i]), float(coords[i+1])] for i in range(0,len(coords),2)]))
            if rows:
                try:
                    encode_labels(rows)
                except ValueError as error:
                    raise ValueError(f'{label}: {error}') from error
        print(f'{split}: {len(images)} paires vérifiées')
    print('Contrôle structurel réussi. La conformité visuelle reste à vérifier humainement.')


def run_server(port):
    class Handler(BaseHTTPRequestHandler):
        def send(self, status, body, content_type='application/json'):
            data = json.dumps(body, ensure_ascii=False).encode() if content_type == 'application/json' else body
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path == '/':
                return self.send(200, (WORK/'editor.html').read_bytes(), 'text/html; charset=utf-8')
            if url.path == '/manifest':
                return self.send(200, MANIFEST)
            name = parse_qs(url.query).get('photo', [''])[0]
            if name in PHOTOS:
                if url.path == '/image':
                    path = WORK/PHOTOS[name]['image']
                    kind = 'image/png' if path.suffix.lower()=='.png' else 'image/jpeg'
                    return self.send(200, path.read_bytes(), kind)
                if url.path == '/draft':
                    drafts = sorted((WORK/'drafts').glob(f'{name}_*.json'), key=lambda p:p.stat().st_mtime_ns)
                    draft = json.loads(drafts[-1].read_bytes()) if drafts else {'rows': []}
                    presentation = WORK/'presentation'/f'{name}.json'
                    if presentation.is_file():
                        draft['presentation'] = json.loads(presentation.read_bytes())
                    return self.send(200, draft)
            self.send(404, {'error':'Introuvable'})

        def do_POST(self):
            try:
                if self.path != '/save' or self.headers.get('Origin') not in (None, f'http://127.0.0.1:{port}'):
                    raise ValueError('Requête refusée.')
                length = int(self.headers.get('Content-Length','0'))
                if not 0 < length <= 2_000_000:
                    raise ValueError('Taille invalide.')
                data = json.loads(self.rfile.read(length))
                name, rows = data['photo'], data['rows']
                photo = PHOTOS[name]
                labels = encode_labels(rows) if rows else ''
                version = f'{name}_{uuid.uuid4().hex}'
                record = dict(photo=name, image_sha256=photo['sha256'], rows=rows, portions=group_portions(rows, CLASSES))
                if data.get('export') is True:
                    if photo['export_blocked']:
                        raise ValueError('Export bloqué : quinoa visible, hors vocabulaire.')
                    if data.get('reviewed') is not True or not labels:
                        raise ValueError('Validez tous les contours et toutes les régions visibles.')
                    present = {row['class_id'] for row in rows}
                    missing = set(photo.get('required_class_ids', [])) - present
                    if missing:
                        names = ', '.join(CLASSES[str(i)] for i in sorted(missing))
                        raise ValueError(f'Export incomplet. Contours requis : {names}.')
                    if present.intersection(photo.get('forbidden_class_ids', [])):
                        raise ValueError('Retirez la classe rice du test 6. La portion visible est du quinoa.')
                    image = WORK/photo['image']
                    if hashlib.sha256(image.read_bytes()).hexdigest() != photo['sha256']:
                        raise ValueError('Image de référence modifiée.')
                    folder = WORK/'reviewed'/version
                    folder.mkdir()
                    shutil.copy2(image, folder/image.name)
                    (folder/f'{image.stem}.txt').write_text(labels, encoding='utf-8')
                    (folder/'review.json').write_text(json.dumps(dict(record,reviewed=True),indent=2), encoding='utf-8')
                    return self.send(200, {'path':str(folder)})
                path = WORK/'drafts'/f'{version}.json'
                with path.open('x',encoding='utf-8') as stream:
                    json.dump(record,stream,indent=2,allow_nan=False)
                self.send(200, {'path':str(path)})
            except (KeyError,ValueError,TypeError,OSError) as error:
                self.send(400, {'error':str(error)})

    with ThreadingHTTPServer(('127.0.0.1',port),Handler) as server:
        print(f'http://127.0.0.1:{port}/',flush=True)
        server.serve_forever()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8770)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        try:
            verify_dataset()
        except (ValueError,OSError,KeyError) as error:
            parser.exit(1,f'{error}\n')
    else:
        run_server(args.port)
