"""Photo workflow attached to the local nutrition server."""
import json
import hashlib
import os
from html import escape
from io import BytesIO
import re
from threading import Lock
from urllib.parse import parse_qs
from uuid import uuid4

import cv2
import numpy as np
from PIL import Image, ImageOps

from smartnutrifit.detection_corrections import CorrectionStore, atomic_json, prepare_selection, save_selection
from smartnutrifit.chatbot import ChatService, widget_html
from smartnutrifit.chat_context import build_context
from smartnutrifit.service_context import service_context
from smartnutrifit.food_mass import FoodMass, allocate
from smartnutrifit.nutrition import NUTRIENTS, calculate
from smartnutrifit.weight import DICTIONARY, MARKER_ID, SIDE_CM, build_profiles, detect_scale, union_area


PHOTO_UI_VERSION = 'persistent-corrections-v2'


FRENCH_NAMES = {
    "pineapple": "Ananas", "watermelon": "Pastèque",
    "lettuce": "Laitue",
    "tomato": "Tomate",
    "noodles": "Pâtes", "pizza": "Pizza",
    "steak": "Steak de bœuf",
    "French beans": "Haricots verts", "green beans": "Haricots verts",
    "salmon": "Saumon", "chicken": "Poulet",
    'sausage': 'Saucisse', 'corn': 'Maïs', 'cauliflower': 'Chou-fleur',
    'potato': 'Pomme de terre', 'strawberry': 'Fraises', 'blueberry': 'Myrtilles',
    'kiwi': 'Kiwi', 'shrimp': 'Crevettes', 'pasta': 'Pâtes', 'rice': 'Riz',
    'carrot': 'Carottes', 'broccoli': 'Brocoli', 'fish': 'Poisson', 'egg': 'Œufs', 'bread': 'Pain', 'avocado': 'Avocat',
    'cucumber': 'Concombre', 'cilantro mint': 'Herbes aromatiques',
}
CIQUAL_ASSUMPTIONS = {
    "13002": "Hypothèse ananas cru, chair sans peau. Lipides : borne haute Ciqual de 0,5 g pour 100 g.",
    "13036": "Hypothèse pastèque crue, chair sans peau ni pépins. Lipides : borne haute Ciqual de 0,5 g pour 100 g.",
    "20031": "Laitue crue, sans assaisonnement comptabilisé.",
    "20385": "Hypothèse tomate crue. Les lipides Ciqual sont inférieurs à 0,5 g pour 100 g. Le calcul utilise cette borne haute.",
    "25516": "Portion de pizza avec sa garniture. Référence Ciqual moyenne, recette exacte inconnue.",
    "6200": "Hypothèse : steak de bœuf grillé ou poêlé.",
    "20030": "Haricots verts cuits comme référence.",
    "4048": "Pomme de terre cuite, aliment moyen comme référence.",
    "26229": "Hypothèse de démonstration : saumon grillé ou poêlé.",
    '36018': 'Hypothèse de préparation : filet de poulet sans peau, grillé ou poêlé.',
    '22505': 'Œuf au plat sans matière grasse ajoutée comme référence.',
    '7110': 'Pain complet ou intégral comme référence. Le type exact reste à vérifier.',
    '13004': 'Avocat cru, chair seule. Ciqual indique des traces de glucides, comptées à 0 dans la somme.',
    '30011': 'Saucisse cuite de type Toulouse comme référence. Le type exact reste à vérifier.',
    '20066': 'Maïs doux en grains, en conserve et égoutté comme référence.',
    '20017': 'Chou-fleur cuit à l’eau comme référence.',
    '9811': 'Pâtes standard cuites nature comme référence.',
    '10007': 'Crevettes cuites comme référence.',
}
NUTRIENT_UNITS = ('kcal', 'g de protéines', 'g de glucides', 'g de lipides')


def french_name(name):
    return FRENCH_NAMES.get(name, name)


def format_nutrients(values):
    return ' · '.join(f'{values[key]:.1f} {unit}' for key, unit in zip(NUTRIENTS, NUTRIENT_UNITS))


def assess_reliability(result, metrics, global_weight, allocations, overlaps):
    """Flag review conditions without changing estimates or nutrient arithmetic."""
    warnings = []
    if global_weight is not None:
        if not allocations:
            warnings.append('Poids global disponible, mais aucune surface exploitable pour le répartir.')
        elif round(sum(allocations.values()) * 100) != round(global_weight * 100):
            warnings.append('La somme des poids répartis ne correspond pas au poids global FoodCNN.')
        if global_weight < 50 or global_weight > 1500:
            warnings.append('Poids global inhabituel pour une assiette individuelle (repère indicatif : 50 à 1 500 g).')
        if len(allocations) > 1 and max(allocations.values()) > .85 * global_weight:
            warnings.append('Une portion reçoit plus de 85 % du poids global. Vérifiez les surfaces visibles et les aliments masqués.')
    if any(metric['needs_class_review'] for metric in metrics):
        warnings.append('Au moins une classe alimentaire reste incertaine.')
    if overlaps:
        warnings.append('Des portions concurrentes restent présentes dans le calcul.')
    if any(metric['service_context']['status'] != 'served' for metric in metrics):
        warnings.append('L’inclusion d’au moins une portion dans le repas reste incertaine.')
    status = 'uncertain' if warnings else 'complete' if result['complete'] else 'partial'
    return status, warnings


def find_duplicate(first, second, first_mask, second_mask):
    """Suggest a winner only for almost identical single-instance masks."""
    common = np.count_nonzero(first_mask & second_mask)
    sizes = [np.count_nonzero(first_mask), np.count_nonzero(second_mask)]
    if not min(sizes):
        return None
    iou = common / (sum(sizes) - common)
    coverage = min(common / size for size in sizes)
    if iou < .9:
        return None
    winner, loser = sorted((first, second), key=lambda row: row['score'], reverse=True)
    margin = winner['score'] - loser['score']
    rule = None
    if iou >= .98 and loser['score'] <= .50:
        if coverage >= .99 and winner['score'] >= .75 and margin >= .25:
            rule = 'existing_near_identical'
        elif coverage >= .985 and winner['score'] >= .85 and margin >= .35:
            rule = 'near_identical_large_score_gap'
    return dict(first=first['name'], second=second['name'], iou=iou, coverage=coverage,
                first_score=first['score'], second_score=second['score'], score_gap=margin,
                rule=rule, ignored_class=loser['class_id'] if rule else None)


def resolve_duplicate_pair(first, second, masks):
    a, b = masks[first['id']], masks[second['id']]
    decision = find_duplicate(first, second, a, b)
    if decision and decision['rule'] == 'near_identical_large_score_gap':
        shared = a & b
        competitors = [key for key, mask in masks.items()
                       if key not in (first['id'], second['id'])
                       and np.count_nonzero(mask & shared) >= .5 * max(1, np.count_nonzero(mask))]
        if competitors:
            decision.update(ignored_class=None, blocked_by_instances=competitors)
    return decision


def print_marker():
    marker = cv2.aruco.generateImageMarker(DICTIONARY, MARKER_ID, 6)
    squares = ''.join(f'<rect x="{x}" y="{y}" width="1" height="1"/>'
                      for y, x in zip(*np.where(marker == 0)))
    return f"""<!doctype html><html lang="fr"><meta charset="utf-8"><title>Repère Smart NutriFit</title>
<h1>Repère ArUco 7</h1><p>Imprimez à 100 %, taille réelle. Désactivez l’ajustement à la page.
À la règle, vérifiez 50 mm sur les deux côtés du carré noir extérieur. Si la mesure diffère, réimprimez.
Conservez la marge blanche. Posez le repère à la hauteur de la surface d’appui des aliments.</p>
<svg xmlns="http://www.w3.org/2000/svg" width="70mm" height="70mm" viewBox="-1.2 -1.2 8.4 8.4">
<rect x="-1.2" y="-1.2" width="8.4" height="8.4" fill="white"/>{squares}</svg></html>"""


def make_photo_workflow(root, catalog, suggestions, device, *, jobs=None,
                        demo_chicken_only=False, demo_salmon_only=False):
    demo_names = {}
    demo_references = {}
    notices = []
    if demo_chicken_only:
        demo_names['chicken duck'] = 'chicken'
        demo_references['chicken duck'] = '36018'
        notices.append('poulet uniquement pour la volaille')
    if demo_salmon_only:
        demo_names['fish'] = 'salmon'
        demo_references['fish'] = '26229'
        notices.append('saumon uniquement pour le poisson')
    suggestions = {**suggestions, **demo_references}
    demo_notice = (f'<p><strong>Mode démonstration · {escape(" · ".join(notices))}.</strong> '
                   'Les classes génériques sont interprétées selon ce périmètre.</p>' if notices else '')

    def display_name(name):
        return french_name(demo_names.get(name, name))

    lock = Lock()
    pipeline = None
    food_mass = None
    chat = ChatService()
    jobs = jobs if jobs is not None else root / 'results/nutrition/photo'
    correction_store = CorrectionStore(root / 'results/manual_detection_corrections')
    config = root / 'portion_calibration.json'

    def page(handler, content, status=200):
        html = f"""<!doctype html><html lang="fr"><meta charset="utf-8"><title>Smart NutriFit · Photo</title>
<style>body{{font:16px system-ui;margin:2rem auto;max-width:1050px;padding:0 1rem}}img{{max-width:100%}}
article{{background:#f1f6f2;border-radius:.6rem;padding:.5rem 1rem;margin:.6rem 0}}summary{{cursor:pointer}}
td,th{{padding:.45rem;text-align:left}} input,select,button{{font:inherit;margin:.2rem}} input[type=number]{{width:9rem}}</style>
<h1>Analyse nutritionnelle par photo</h1><p><a href="/repere">Imprimer le repère ArUco</a> · <a href="/manuel">Calcul manuel existant</a></p>{demo_notice}{content}</html>"""
        send(handler, html.encode(), 'text/html; charset=utf-8', status)

    def send(handler, raw, mime, status=200):
        handler.send_response(status)
        handler.send_header('Content-Type', mime)
        handler.send_header('Content-Length', str(len(raw)))
        handler.send_header('Cache-Control', 'no-store')
        handler.send_header('X-SmartNutriFit-Photo-UI', PHOTO_UI_VERSION)
        if getattr(handler, '_snf_chat_cookie', None):
            handler.send_header('Set-Cookie', handler._snf_chat_cookie)
        handler.end_headers()
        handler.wfile.write(raw)

    def process(handler, path):
        nonlocal pipeline, food_mass
        if chat.handle(handler, path):
            return
        if path == '/repere' and handler.command == 'GET':
            return send(handler, print_marker().encode(), 'text/html; charset=utf-8')
        if path == '/photo' and handler.command == 'GET':
            return page(handler, """<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root:has(.photo-intro){color-scheme:light;background:radial-gradient(ellipse at 18% 0%,#dff6eb 0%,transparent 55%),linear-gradient(145deg,#f4f8f6,#edf3f1);color:#142d26;font-family:system-ui,sans-serif;min-height:100%}
body:has(.photo-intro){box-sizing:border-box;display:flex;flex-direction:column;width:min(100% - 2rem,720px);margin:clamp(1rem,6vh,4.5rem) auto;padding:clamp(1.4rem,5vw,3.5rem);border:1px solid #dcebe4;border-radius:28px;background:#fff;box-shadow:0 20px 60px #123d2920}
body:has(.photo-intro)>h1{margin:.9rem 0 .8rem;font-size:clamp(2rem,6vw,3.3rem);line-height:1.05;letter-spacing:-.05em;text-wrap:balance}
body:has(.photo-intro)>h1+p{display:flex;align-items:center;flex-wrap:wrap;gap:.55rem;margin:.4rem 0 1.2rem;color:#527168}
body:has(.photo-intro)>h1+p a{color:#075d43;background:#eef8f3;padding:.55rem .8rem;border-radius:100px;text-decoration:none;font-weight:650;font-size:.9rem;transition:background .18s}
body:has(.photo-intro)>h1+p a:hover{background:#d7f0e4}
body:has(.photo-intro)>h1+p+p{margin:0 0 1rem;background:#f2f7f4;border-left:3px solid #56a988;border-radius:8px;padding:.8rem 1rem;color:#395a4d;font-size:.9rem;line-height:1.5}
.photo-intro{margin:0 0 1.25rem;color:#476259;line-height:1.6}
.photo-brand{order:-1;display:flex;align-items:center;gap:.65rem;color:#075d43;font-weight:800;letter-spacing:-.025em;font-size:1.18rem}
.photo-brand svg,.photo-select svg{width:1.25rem;height:1.25rem}
.photo-brand span,.photo-select-icon{display:grid;place-items:center;width:2.5rem;height:2.5rem;border-radius:.8rem;background:#e0f5eb;color:#087750}
.photo-select{display:grid;justify-items:center;gap:.55rem;border:1.5px dashed #73b69f;background:#f7fcf9;border-radius:18px;padding:clamp(1rem,4vw,2rem);text-align:center;transition:background .18s,border-color .18s}
.photo-select:hover,.photo-select:focus-within{background:#edf9f2;border-color:#087750}
.photo-select label{font-weight:750;cursor:pointer}
.photo-select small{color:#476259}
.photo-select #photo{box-sizing:border-box;margin:.35rem 0 0;max-width:100%;width:22rem;color:#38584c;font-size:.9rem}
.photo-select #photo::file-selector-button{font:inherit;font-weight:700;color:#075d43;border:1px solid #b8dfcf;border-radius:.55rem;background:#e6f6ee;padding:.55rem .7rem;margin-inline-end:.6rem;cursor:pointer}
body:has(.photo-intro) #launch{margin:1rem 0 0;border:0;border-radius:12px;padding:.9rem 1rem;background:#087750;color:white;font-weight:750;cursor:pointer;box-shadow:0 6px 16px #08775030;transition:background .18s,transform .18s}
body:has(.photo-intro) #launch:hover:not(:disabled){background:#065e40;transform:translateY(-1px)}
body:has(.photo-intro) #launch:disabled{opacity:.65;cursor:wait}
body:has(.photo-intro) :focus-visible{outline:3px solid #087750;outline-offset:4px}
body:has(.photo-intro) #status{margin:.8rem 0 0;color:#395a4d;overflow-wrap:anywhere}
body:has(.photo-intro) #status:empty{display:none}
@media(prefers-reduced-motion:reduce){body:has(.photo-intro) *{transition:none!important}}
</style>
<div class="photo-brand"><span aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M20 4C10 4 5 8 5 14a5 5 0 0 0 5 5c6 0 10-5 10-15ZM4 20l8-8"/></svg></span>Smart NutriFit</div>
<p class="photo-intro">Importez une photo du repas. Le calcul démarre automatiquement. Le repère ArUco reste facultatif.</p>
<div class="photo-select">
<span class="photo-select-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h4l2-3h4l2 3h4a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2Z"/><circle cx="12" cy="13" r="3"/></svg></span>
<label for="photo">Sélectionner une photo</label><small>JPEG ou PNG</small>
<input type="file" id="photo" accept="image/png,image/jpeg">
</div><button id="launch">Analyser mon repas</button>
<p id="status" role="status"></p><script>
launch.onclick=async()=>{const file=document.getElementById('photo').files[0];if(!file)return;
launch.disabled=true;const statusBox=document.getElementById('status');statusBox.textContent='Analyse en cours…';
try{const r=await fetch('/photo',{method:'POST',body:file});const t=await r.text();
if(!r.ok)throw Error(t);location.href=t;}catch(e){statusBox.textContent=e.message;launch.disabled=false;}};
</script>""")
        if handler.command == 'POST' and handler.headers.get('Origin') not in (
            None, f'http://127.0.0.1:{handler.server.server_port}', f'http://localhost:{handler.server.server_port}'):
            raise ValueError('Origine de la requête refusée.')
        if path == '/photo':
            length = int(handler.headers.get('Content-Length', '0'))
            if not 0 < length <= 20_000_000:
                raise ValueError('La photo doit faire moins de 20 Mo.')
            upload_bytes = handler.rfile.read(length)
            if len(upload_bytes) != length:
                raise ValueError('Photo incomplete.')
            with Image.open(BytesIO(upload_bytes)) as image:
                if image.format not in ('PNG', 'JPEG') or image.width * image.height > 16_000_000:
                    raise ValueError('Utilisez un JPEG ou PNG de 16 mégapixels maximum.')
                image = ImageOps.exif_transpose(image).convert('RGB')
            job = jobs / uuid4().hex
            job.mkdir(parents=True)
            image.save(job / 'photo.png')
            atomic_json(job / 'source_image.json', dict(upload_sha256=hashlib.sha256(upload_bytes).hexdigest(),
                processed_sha256=hashlib.sha256((job / 'photo.png').read_bytes()).hexdigest(), identity_scope='uploaded_file_bytes'))
            with lock:
                if pipeline is None:
                    from smartnutrifit.recognition import RecognitionPipeline
                    pipeline = RecognitionPipeline(device=device, root=root)
                pipeline.predict(job / 'photo.png', job / 'prediction', find_alternatives=True, compose_pizza=True,
                                 multiscale=os.environ.get("SMARTNUTRIFIT_MULTISCALE", "1") != "0")
                try:
                    if food_mass is None:
                        food_mass = FoodMass(root.parent / 'FoodCNN-main', device)
                    meal_mass = food_mass.predict(image)
                except (OSError, RuntimeError, ValueError) as error:
                    print(f'FoodCNN: {error}', flush=True)
                    meal_mass = {'error': 'FoodCNN indisponible ou poids inexploitable. Vous pouvez saisir les poids.'}
                (job / 'meal_mass.json').write_text(json.dumps(meal_mass), encoding='utf-8')
            return send(handler, f'/photo/{job.name}'.encode(), 'text/plain; charset=utf-8')

        match = re.fullmatch(r'/photo/([a-f0-9]{32})(/preview)?', path)
        if not match:
            return handler.send_error(404)
        job = jobs / match[1]
        prediction = job / 'prediction'
        payload = json.loads((prediction / 'predictions.json').read_bytes())
        form = {}
        if handler.command == 'POST':
            length = int(handler.headers.get('Content-Length', '0'))
            if not 0 < length <= 32768:
                raise ValueError('Taille de formulaire invalide.')
            form = {key: values[0] for key, values in parse_qs(
                handler.rfile.read(length).decode(), keep_blank_values=True).items()}
        correction_state = prepare_selection(job, prediction, payload['visible_ingredients'], form,
                                             correction_store, posted=handler.command == 'POST')
        excluded_indices = set(correction_state['ignored_indices'])
        correction_action = form.get('action')
        correction_revision = form.get('corrections_revision', correction_state['revision'])
        if correction_action == 'reset_corrections':
            form = {}
        image = cv2.imread(str(job / 'photo.png'))
        try:
            transform, marker = detect_scale(image)
            calibration = f'Repère détecté · côté de référence {SIDE_CM:g} cm'
        except ValueError as error:
            transform, marker, calibration = None, None, str(error)
        data = payload['visible_ingredients']
        mass_path = job / 'meal_mass.json'
        meal_mass = json.loads(mass_path.read_bytes()) if mass_path.is_file() else {}
        global_weight = meal_mass.get('grams')
        if global_weight is None:
            mass_notice = meal_mass.get('error', 'Rechargez cette photo pour obtenir une estimation FoodCNN.')
        else:
            mass_notice = f'Poids total estimé par FoodCNN · {global_weight:.0f} g · {meal_mass["device"]}'
        if not data['portions']:
            mass_notice += ' · YOLO ne détecte aucune portion. Ajoutez les aliments manuellement.'
        names = {int(i): name for i, name in data['class_names'].items()}
        if match[2]:
            preview = image.copy()
            for portion in data['portions']:
                active_indices = [i for i in portion['region_indices'] if i not in excluded_indices]
                if not active_indices:
                    continue
                masks = [cv2.imread(str(prediction / data['instances'][i]['mask_file']), 0)
                         for i in active_indices]
                union = np.logical_or.reduce(masks).astype(np.uint8)
                contours, _ = cv2.findContours(union, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
                color = tuple(int(x) for x in np.random.default_rng(portion['class_id']).integers(65, 255, 3))
                cv2.drawContours(preview, contours, -1, color, 2)
                y, x = np.nonzero(union)
                if x.size:
                    cv2.putText(preview, display_name(portion['name']) if portion['name'] in demo_names else portion['name'], (int(x.min()), max(15, int(y.min()))),
                                cv2.FONT_HERSHEY_SIMPLEX, .6, color, 2)
            if marker is not None:
                cv2.polylines(preview, [np.rint(marker).astype(np.int32)], True, (0, 255, 255), 3)
            return send(handler, cv2.imencode('.png', preview)[1].tobytes(), 'image/png')

        settings = json.loads(config.read_bytes())
        alternatives = data.get('alternatives', {})
        choice = form.get('alternative')
        if choice:
            key, _, class_id = choice.partition(':')
            if not any(str(item['class_id']) == class_id for item in alternatives.get(key, [])):
                raise ValueError('Alternative YOLO inconnue.')
            form['class-' + key] = class_id
            form.pop('food-' + key, None)
        profiles = build_profiles(settings['samples'])
        approved = {(p['class_id'], p['preparation']): p['max_mae_g'] for p in settings['approved_profiles']}
        calibration_images = {s['image_sha256'] for s in settings['samples'] if s['split'] == 'calibration'}
        portions = data['portions']
        single_instances = [data['instances'][p['region_indices'][0]]
                            for p in portions if len(p['region_indices']) == 1]
        instance_masks = {r['id']: cv2.imread(str(prediction / r['mask_file']), 0) > 0
                          for r in data['instances']}
        decisions = []
        for index, first in enumerate(single_instances):
            for second in single_instances[index + 1:]:
                decision = resolve_duplicate_pair(first, second, instance_masks)
                if decision:
                    decisions.append(decision)
        ignored = {d['ignored_class'] for d in decisions if d['ignored_class'] is not None}
        # Retain all candidates when several near-identical pairs conflict.
        if len(decisions) != 1:
            ignored.clear()
        if data.get('postprocessing', {}).get('mode') == 'combined-crossclass':
            ignored.clear()

        for decision in decisions:
            cid = decision['ignored_class']
            decision['excluded_from_calculation'] = bool(cid in ignored and not form.get(f'class-portion-{cid}'))
        uncertain = {p['id'] for p in portions if all(
            data['instances'][index]['score'] < .5 and not data['instances'][index].get('composite') and data['instances'][index].get('resolution', 640) == 640 for index in p['region_indices'])}
        inputs = [(p['id'], p['class_id'], [i for i in p['region_indices'] if i not in excluded_indices]) for p in portions]
        manual_count = int(form.get('manual_count', '1'))
        if not 1 <= manual_count <= 30:
            raise ValueError('Nombre de lignes manuelles invalide.')
        inputs += [(f'manual-{i}', '', []) for i in range(manual_count)]
        rows, entries, fields, metrics = [], {}, [], []
        grouped = {}
        for key, original, indices in inputs:
            cid = form.get('class-' + key, '' if original in ignored else str(original))
            prep = form.get('prep-' + key, '').strip()
            grams = form.get('grams-' + key, '')
            real = form.get('real-' + key, '')
            code = form.get('food-' + key, '')
            options = ['<option value="">Ignorer / choisir</option>'] + [
                f'<option value="{i}" {"selected" if str(i)==cid else ""}>{escape(display_name(n))}</option>'
                for i, n in names.items() if i]
            if cid and (indices or not original):
                if int(cid) not in names or int(cid) == 0:
                    raise ValueError('Classe invalide.')
                name = names[int(cid)]
                corrected = str(original) != cid
                if corrected and original and code == suggestions.get(names[original].lower()):
                    code = ''
                if ('food-' + key not in form or corrected and not code) and (corrected or key not in uncertain or name in demo_references or name in ('steak', 'lettuce')):
                    code = suggestions.get(name.lower(), '')
                group = grouped.setdefault((int(cid), prep), dict(id=key, name=name, indices=[],
                    manual=False, grams='', real='', code='', origins=[], uncertain=False))
                group['uncertain'] |= key in uncertain and not corrected
                group['indices'].extend(indices)
                group['manual'] |= not indices
                group['origins'].append(names.get(original) if indices else None)
                for field, value in (('grams', grams), ('real', real), ('code', code)):
                    if value:
                        if group[field] and (field != 'code' or group[field] != value):
                            raise ValueError('Pour une portion regroupée, saisissez un seul poids et une seule référence.')
                        group[field] = value
            foods = ['<option value="">Choisir une fiche</option>'] + [
                f'<option value="{escape(k)}" {"selected" if k==code else ""}>{escape(v["label"])}</option>'
                for k, v in catalog['foods'].items()]
            origin = escape(display_name(names.get(original, 'Ajout manuel · sans masque')))
            fields.append(f'<tr><td>{origin}</td><td><select name="class-{key}">{"".join(options)}</select></td>'
                f'<td><input name="prep-{key}" value="{escape(prep)}" list="preparations"></td>'
                f'<td><select name="food-{key}">{"".join(foods)}</select></td>'
                f'<td><input type="number" min="0" step="any" name="grams-{key}" value="{escape(grams)}"></td>'
                f'<td><input type="number" min="0" step="any" name="real-{key}" value="{escape(real)}"></td></tr>')
        unions = {}
        for group in grouped.values():
            if group['indices']:
                masks = [cv2.imread(str(prediction / data['instances'][i]['mask_file']), 0)
                         for i in group['indices']]
                unions[group['id']] = np.logical_or.reduce(masks)
        overlaps = []
        visible = [(group['name'], group['id']) for group in grouped.values() if group['id'] in unions]
        for index, (first, first_id) in enumerate(visible):
            for second, second_id in visible[index + 1:]:
                if first == second:
                    continue
                a, b = unions[first_id], unions[second_id]
                overlap = np.count_nonzero(a & b) / max(1, np.count_nonzero(a | b))
                if overlap >= .9:
                    overlaps.append(dict(first=first, second=second, iou=overlap))
        context = service_context(image, unions)
        allocations = allocate(global_weight, unions) if global_weight is not None else {}
        for (cid, prep), group in grouped.items():
            key = group['id']
            area = None
            if transform is not None and group['indices']:
                try:
                    area = union_area([unions[key]], transform)
                except ValueError:
                    pass
            profile = profiles.get((cid, prep))
            estimate = allocations.get(key)
            source = 'foodcnn_area_share'
            if (profile and area is not None and not group['manual']
                    and (cid, prep) in approved and profile['mae_g'] <= approved[cid, prep]
                    and payload['image']['sha256'] not in calibration_images
                    and form.get('geometry') == 'yes'
                    and profile['min_cm2'] <= area <= profile['max_cm2']):
                estimate = round(area * profile['g_per_cm2'], 2)
                source = 'estimated'
            rows.append(dict(id=key, corrected_name=demo_names.get(group['name'], group['name']), original_name=', '.join(
                name for name in group['origins'] if name) or None))
            entries[key] = dict(food_code=group['code'], grams=group['grams'] or (
                str(estimate) if estimate is not None else ''),
                weight_source='user_entered' if group['grams'] else source)
            measured = float(group['real']) if group['real'] else None
            if measured is not None and payload['image']['sha256'] in calibration_images:
                raise ValueError('Cette photo est réservée à la calibration.')
            if measured is not None and (not np.isfinite(measured) or measured <= 0):
                raise ValueError('La pesée de validation doit être positive et finie.')
            area_px2 = int(np.count_nonzero(unions[key])) if key in unions else None
            metrics.append(dict(service_context=context.get(key, {'status': 'served'}), area_px2=area_px2, needs_class_review=group['uncertain'], allocation_g=allocations.get(key), class_id=cid, preparation=prep, area_cm2=area, estimate_g=estimate,
                                weight_scale_g=measured, profile=profile,
                                error_g=estimate-measured if estimate is not None and measured is not None else None))
        result = calculate(rows, entries, catalog)
        result['manual_detection_corrections'] = dict(image_sha256=correction_state['image_sha256'],
            ignored_indices=sorted(excluded_indices), ignored=correction_state['selectors'],
            matching=correction_state['matching_diagnostics'], scope='Manual exclusions separate from immutable YOLO predictions', raw_predictions_file=str(prediction / 'predictions.json'))
        served = [row for row, metric in zip(rows, metrics, strict=True)
                  if metric['service_context']['status'] == 'served']
        if len(served) < len(rows):
            result['subtotal'] = calculate(served, entries, catalog)['subtotal']
            result['meal_totals'] = None
            result['complete'] = False
        status, reliability_warnings = assess_reliability(result, metrics, global_weight, allocations, overlaps)
        if correction_state['unmatched'] and correction_action != 'reset_corrections':
            status = 'uncertain'
            reliability_warnings.append('Des corrections enregistrees ne correspondent plus aux masques actuels ; verification requise.')
        result.update(analysis_status=status, reliability_warnings=reliability_warnings)
        if status == 'uncertain':
            result.update(complete=False, meal_totals=None)
        summary = []
        indeterminate = []
        sources = {'estimated': 'estimé par ArUco', 'user_entered': 'saisi',
                   'foodcnn_area_share': 'poids réparti automatiquement'}
        for row, metric in zip(result['rows'], metrics):
            area = metric['area_cm2']
            pixels = metric['area_px2']
            surface = (f'Surface visible : {pixels:,} px²'.replace(',', ' ')
                       if pixels else 'Surface de segmentation indisponible')
            if area is not None:
                surface += f' · {area:.1f} cm² (calibrée)'
            weight = ('Poids non estimable automatiquement' if row['weight_g'] is None else
                      f"{row['weight_g']:.0f} g ({sources[row['weight_source']]})")
            name = row['validated_name']
            if row['nutrients'] is not None:
                values = format_nutrients(row['nutrients'])
            elif row['food_code']:
                values = 'Poids manquant'
            else:
                values = 'Aucune fiche Ciqual sélectionnée'
            reference = row['reference']['label'] if row['reference'] else ''
            hypothesis = CIQUAL_ASSUMPTIONS.get(row['food_code'], '')
            if metric['needs_class_review']:
                hypothesis = (hypothesis + ' Détection incertaine · vérifiez la classe dans les corrections.').strip()
            error = metric['error_g']
            choices = []
            for alternative in alternatives.get(row['ingredient_id'], []):
                if alternative['class_id'] == metric['class_id']:
                    continue
                label = escape(display_name(alternative['name']))
                identifier = escape(row['ingredient_id'])
                choices.append(
                    f'<p>Score initial sur cette zone {alternative["primary_score"]:.1%} · '
                    f'Autre possibilité <button form="corrections" name="alternative" '
                    f'value="{identifier}:{alternative["class_id"]}">{label} '
                    f'({alternative["score"]:.1%})</button></p>')
            uncertain_service = metric['service_context']['status'] == 'indeterminate'
            cards = indeterminate if uncertain_service else summary
            if uncertain_service:
                hypothesis = (hypothesis + ' Inclusion dans le repas incertaine. Valeurs indicatives hors du sous-total.').strip()
            cards.append(f'<article><h3>{escape(display_name(name))}</h3><p>{surface} · {weight}</p>'
                           f'<p class="result-nutrients">{escape(values)}</p><small>{escape(reference)}</small><p>{escape(hypothesis)}</p>'
                           + (f'<p>Erreur face à la balance {error:+.2f} g</p>' if error is not None else '')
                           + ''.join(choices) + '</article>')
        totals = result['subtotal']
        title = ('Total nutritionnel des portions affichées' if result['complete']
                 else 'Bilan incomplet · Sous-total des portions calculables')
        if indeterminate:
            title = 'Bilan incomplet · Sous-total des aliments servis calculables'
        if status == 'uncertain':
            title += ' · Analyse incertaine'
        total = title + ' · ' + (format_nutrients(totals) if totals else 'Aucune valeur calculable')
        warnings = ''.join(
            f'<p role="status">Doublon probable · {escape(display_name(item["first"]))} et '
            f'{escape(display_name(item["second"]))} · IoU {item["iou"]:.2%}. '
            'Vérifiez la photo puis choisissez Ignorer pour la détection en trop.</p>'
            for item in overlaps)
        warnings += ''.join(f'<p role="status">{escape(message)}</p>' for message in reliability_warnings)
        for decision in decisions:
            cid = decision['ignored_class']
            if cid in ignored and not form.get(f'class-portion-{cid}'):
                warnings += (f'<p role="status">{escape(display_name(names[cid]))} écartée automatiquement '
                             f'comme doublon probable (IoU {decision["iou"]:.2%}). '
                             'La classe reste réactivable dans les corrections.</p>')
        saved_notice = ''
        if correction_action in ('save_corrections', 'reset_corrections'):
            save_selection(job, correction_state, correction_store, correction_revision)
            saved_notice = ('<p role="status"><strong>Corrections enregistrées avec succès pour cette photo.</strong></p>'
                            if correction_action == 'save_corrections' else
                            '<p role="status"><strong>Corrections enregistrées annulées. Prédictions YOLO rétablies.</strong></p>')
        correction_notice = ''
        if correction_state['saved_indices'] and set(correction_state['saved_indices']) & excluded_indices:
            correction_notice += '<p role="status"><strong>Corrections enregistrées appliquées</strong> · Bilan après correction manuelle, distinct des performances brutes YOLO.</p>'
        elif excluded_indices:
            correction_notice += '<p role="status">Exclusions de cette analyse non enregistrées définitivement.</p>'
        if correction_state['unmatched'] and correction_action != 'reset_corrections':
            correction_notice += '<p role="status">Certaines corrections ne correspondent plus aux masques actuels : elles ne sont pas appliquées automatiquement. Vérifiez les détections.</p>'
        if not correction_state['image_sha256']:
            correction_notice += '<p>Ancienne analyse : réimportez la photo pour mémoriser les corrections par empreinte du fichier original.</p>'
        if data['instances'] and len(excluded_indices) == len(data['instances']):
            correction_notice += '<p>Toutes les détections sont ignorées. Aucun bilan complet ne peut être établi ; réactivez les détections correctes.</p>'
        detection_controls = []
        for item in correction_state['available']:
            index = item['index']
            score = data['instances'][index]['score']
            detection_controls.append(f'<label style="display:block"><input type="checkbox" name="ignore-detection-{index}" value="yes" '
                f'{"checked" if index in excluded_indices else ""}> Ignorer #{index} · {escape(display_name(item["name"]))} '
                f'({score:.1%})</label>')
        persistence_disabled = '' if correction_state['image_sha256'] else 'disabled'
        if form.get('action') == 'save':
            (job / f'nutrition_{uuid4().hex}.json').write_text(json.dumps(dict(
                foodcnn=meal_mass, demo_chicken_only=demo_chicken_only, demo_salmon_only=demo_salmon_only, possible_duplicates=decisions, allocated_total_g=round(sum(allocations.values()), 2),
                photo_sha256=payload['image']['sha256'], calibration=calibration, area_method='aruco_planar_area_v1', portions=metrics, **result),
                ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
            saved_notice = '<p role="status"><strong>Résultat enregistré avec succès.</strong></p>'
        errors = [p['error_g'] for p in metrics if p['error_g'] is not None]
        validation = (f'<p>Balance · n={len(errors)} · erreur absolue moyenne {np.mean(np.abs(errors)):.2f} g'
                      f' · biais {np.mean(errors):+.2f} g</p>') if errors else ''
        checked = 'checked' if form.get('geometry') == 'yes' else ''
        preparations = ''.join(f'<option value="{escape(p)}">' for p in sorted({p for _, p in profiles}))
        try:
            chat_context = build_context(result, metrics, meal_mass,
                hypotheses=CIQUAL_ASSUMPTIONS, display_name=display_name,
                duplicates=decisions, overlaps=overlaps, demo_chicken=demo_chicken_only,
                demo_salmon=demo_salmon_only, composition=catalog)
            chat_widget = widget_html(job.name, chat.register(handler, job.name, chat_context))
        except Exception:
            # An optional chat failure must never prevent viewing nutrition results.
            chat_widget = '<p role="status">Conseiller IA momentanément indisponible. Votre bilan reste accessible.</p>'
        return page(handler, f"""<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root:has(.result-brand){{color-scheme:light;background:radial-gradient(ellipse at 18% 0%,#dff6eb 0%,transparent 55%),linear-gradient(145deg,#f4f8f6,#edf3f1);color:#142d26;min-height:100%}}
body:has(.result-brand){{box-sizing:border-box;display:flex;flex-direction:column;width:min(100% - 2rem,1050px);margin:clamp(1rem,5vh,4rem) auto;padding:clamp(1.25rem,5vw,3.5rem);border:1px solid #dcebe4;border-radius:28px;background:#fff;box-shadow:0 20px 60px #123d2920}}
body:has(.result-brand)>h1{{display:none}}
body:has(.result-brand)>h1+p{{order:-1;display:flex;flex-wrap:wrap;align-items:center;gap:.55rem;margin:.35rem 0;color:#527168}}
body:has(.result-brand)>h1+p a{{color:#075d43;background:#eef8f3;padding:.55rem .8rem;border-radius:100px;text-decoration:none;font-weight:650;font-size:.9rem}}
body:has(.result-brand)>h1+p+p{{order:-1;margin:.55rem 0 1.2rem;padding:.8rem 1rem;background:#f2f7f4;border-left:3px solid #56a988;border-radius:8px;color:#395a4d;font-size:.9rem}}
.result-brand{{order:-2;display:flex;align-items:center;gap:.65rem;color:#075d43;font-weight:800;letter-spacing:-.025em;font-size:1.18rem;margin-bottom:.7rem}}
.result-brand span{{display:grid;place-items:center;width:2.5rem;height:2.5rem;border-radius:.8rem;background:#e0f5eb;color:#087750}}
.result-brand svg{{width:1.25rem;height:1.25rem}}
.result-shell{{min-width:0;line-height:1.55}}
.result-shell h1{{margin:.35rem 0 .8rem;font-size:clamp(1.85rem,5vw,3.25rem);line-height:1.08;letter-spacing:-.05em;text-wrap:balance}}
.result-shell h2{{margin:1.55rem 0 .75rem;line-height:1.2;letter-spacing:-.025em}}
.result-shell p{{margin:.55rem 0}}
.result-shell .result-status{{display:inline-block;padding:.35rem .75rem;border-radius:999px;background:#e0f5eb;color:#075d43;font-weight:750}}
.result-shell .result-status.partial,.result-shell .result-status.uncertain{{background:#fff2d6;color:#684504}}
.result-tech,.result-shell details{{margin:1.15rem 0;padding:1rem;border:1px solid #dcebe4;border-radius:16px;background:#f7faf8;color:#395a4d}}
.result-tech h2{{font-size:1rem;margin:0}}
.result-image{{margin:1rem 0;border:1px solid #dcebe4;border-radius:18px;overflow:hidden;background:#eef8f3}}
.result-image img{{display:block;width:100%;height:auto;max-height:70vh;object-fit:contain}}
.result-image figcaption{{padding:.75rem 1rem;color:#395a4d;font-size:.9rem}}
.result-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:.85rem}}
.result-shell article{{margin:0;padding:1rem;border:1px solid #dcebe4;border-radius:15px;background:#f7faf8;overflow-wrap:anywhere}}
.result-shell article h3{{margin:0 0 .45rem;color:#075d43;font-size:1.15rem}}
.result-shell article small{{color:#395a4d}}
.result-nutrients{{font-weight:700;color:#075d43}}
.result-total{{margin:1rem 0;padding:1rem 1.25rem;border:1px solid #b8dfcf;border-radius:17px;background:#e6f6ee;color:#075d43}}
.result-total h2{{margin:0;font-size:1.15rem}}
.result-alerts>p{{padding:.75rem 1rem;border-left:3px solid #ad7508;border-radius:8px;background:#fff5e1;color:#604008}}
.result-shell details summary{{font-weight:750;color:#075d43}}
.result-table{{overflow-x:auto;margin:.8rem 0}}
.result-table table{{border-collapse:collapse;width:100%}}
.result-table th{{background:#e6f6ee}}
.result-table td,.result-table th{{border-bottom:1px solid #dcebe4}}
.result-shell button,.result-return{{display:inline-block;border:0;border-radius:10px;background:#087750;color:white;padding:.6rem .85rem;font:inherit;font-weight:700;text-decoration:none;cursor:pointer;transition:background .18s}}
.result-shell button:hover,.result-return:hover{{background:#065e40}}
.result-shell :focus-visible{{outline:3px solid #087750;outline-offset:3px}}
@media(prefers-reduced-motion:reduce){{.result-shell *{{transition:none!important}}}}
</style>
<div class="result-brand"><span aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M20 4C10 4 5 8 5 14a5 5 0 0 0 5 5c6 0 10-5 10-15ZM4 20l8-8"/></svg></span>Smart NutriFit</div>
<main class="result-shell" data-photo-ui-version="{PHOTO_UI_VERSION}">
<h1>Résultats de votre analyse nutritionnelle</h1>
<span class="result-status {status}">Analyse {dict(complete='complète', partial='partielle', uncertain='incertaine')[status]}</span>
<p><strong>Estimation expérimentale à partir d’une photo</strong></p>
<section class="result-tech"><h2>Détails de l’analyse</h2><p>{escape(mass_notice)}</p><p>La surface visible répartit le poids global. Une portion manquée ou masquée peut fausser les poids et le total.</p>
<p>ArUco facultatif · {escape(calibration)} · YOLO {escape(payload['execution']['yolo_device'])}</p></section>
<figure class="result-image"><img src="/photo/{job.name}/preview" alt="Contours prédits et repère détecté"><figcaption>Les contours montrent les détections retenues après exclusions manuelles éventuelles. Les prédictions YOLO brutes restent conservées séparément.
Les corrections de classe s’appliquent aux calculs. Une portion ajoutée manuellement nécessite un poids saisi.</figcaption></figure>
{saved_notice}{correction_notice}<div class="result-alerts">{warnings}</div><section aria-label="Résultats nutritionnels"><h2>Aliments considérés comme servis</h2><div class="result-grid">{"".join(summary)}</div></section>
<section class="result-total"><h2>Bilan nutritionnel</h2><p><strong>{total}</strong></p></section>
{('<section><h2>Portions indéterminées</h2><div class="result-grid">' + "".join(indeterminate) + "</div></section>") if indeterminate else ""}
<form id="corrections" method="post"><details {"open" if form else ""}><summary>Corrections facultatives et ArUco</summary><label><input type="checkbox" name="geometry" value="yes" {checked}>
Repère vérifié à 50 mm, même plan d’appui, portions étalées sans empilement</label>
<input type="hidden" name="detection_controls" value="yes">
<input type="hidden" name="corrections_revision" value="{escape(correction_state['revision'], quote=True)}">
<fieldset><legend>Fausses détections · corrections propres à cette photo</legend>
{''.join(detection_controls)}<p>Cochez pour ignorer, décochez pour réactiver. Les autres photos ne sont pas affectées.
Seules les exclusions de détections sont mémorisées ici ; les poids et fiches Ciqual restent dans l’enregistrement nutritionnel.</p>
</fieldset>
<datalist id="preparations">{preparations}</datalist>
<input type="hidden" name="manual_count" value="{manual_count}" id="manual_count">
<div class="result-table" role="region" aria-label="Tableau de corrections" tabindex="0"><table><tr><th>Origine</th><th>Classe corrigée</th><th>Préparation</th><th>Ciqual</th><th>Poids saisi (g)</th><th>Balance (g)</th></tr>
{''.join(fields)}</table></div>
<button name="action" value="calculate">Calculer</button>
<button name="action" value="save">Calculer et enregistrer</button>
<button name="action" value="add" onclick="document.getElementById('manual_count').value++">Ajouter une portion</button></details>
<section class="result-persistent-actions" aria-label="Sauvegarde des corrections permanentes">
<p><strong>Corrections permanentes pour cette photo</strong> · Ouvrez les corrections ci-dessus, cochez les fausses détections, puis enregistrez.</p>
<button type="submit" name="action" value="save_corrections" {persistence_disabled}>Enregistrer les corrections</button>
<button type="submit" name="action" value="reset_corrections" {persistence_disabled}>Annuler les corrections enregistrées de cette photo</button>
{('<p>Réimportez la photo originale : cette ancienne analyse ne possède pas son empreinte d’import.</p>' if persistence_disabled else '')}
</section></form>
{validation}<p><a class="result-return" href="/photo">Analyser une autre photo</a></p></main>{chat_widget}""")

    def route(handler, path):
        try:
            return process(handler, path)
        except (ValueError, OSError, RuntimeError) as error:
            return send(handler, str(error).encode(), 'text/plain; charset=utf-8', 400)
    return route
