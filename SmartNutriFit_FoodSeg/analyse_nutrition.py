"""Serve manual nutrition calculation locally, using only the standard library."""
import argparse
import os
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import parse_qs
from smartnutrifit.nutrition import NUTRIENTS, calculate, load_validation, save_analysis

ROOT = Path(__file__).resolve().parent
DEFAULT_VALIDATION = ROOT / 'examples/manual_portions.json'
SUGGESTIONS = {'rice': '9104', 'broccoli': '20351', 'carrot': '20307', 'kiwi': '13021', 'strawberry': '13014', 'blueberry': '13028', 'shrimp': '10007', 'pasta': '9811', 'noodles': '9811', 'pizza': '25516', 'cauliflower': '20017', 'corn': '20066', 'sausage': '30011', 'egg': '22505', 'bread': '7110', 'avocado': '13004', 'french beans': '20030', 'green beans': '20030', 'potato': '4048', 'steak': '6200', 'tomato': '20385', 'lettuce': '20031', 'pineapple': '13002', 'watermelon': '13036'}


def render(ingredients, catalog, digest, entries=None, result=None, message=''):
    entries = entries or {}
    cells = []
    for row in ingredients:
        identifier = escape(row['id'], quote=True)
        entry = entries.get(row['id'], {})
        choice = entry.get('food_code', SUGGESTIONS.get(row['corrected_name'].lower(), ''))
        options = ['<option value="">Correspondance non renseignée</option>']
        for code, food in catalog['foods'].items():
            values = food['per_100g']
            label = escape(f"{food['label']} · {code} · {values['kcal']} kcal / 100 g")
            options.append(f'<option value="{code}" {"selected" if code == choice else ""}>{label}</option>')
        name = escape(row['corrected_name'])
        grams = escape(entry.get('grams', ''), quote=True)
        cells.append(f'<tr><td>{name}</td><td><select aria-label="Fiche Ciqual pour {name}" name="food-{identifier}">{"".join(options)}</select></td><td><input aria-label="Poids pour {name}" inputmode="decimal" name="grams-{identifier}" value="{grams}" placeholder="g"></td></tr>')
    results = ''
    if result is not None:
        results = '<h2>Résultats</h2><table><tr><th>Ingrédient</th><th>État</th><th>kcal</th><th>Protéines (g)</th><th>Glucides (g)</th><th>Lipides (g)</th></tr>'
        statuses = {'calculated':'Calculé','not_consumed':'Non consommé','missing_reference':'Fiche manquante','missing_weight':'Poids manquant'}
        for row in result['rows']:
            values = ''.join(f'<td>{row["nutrients"][key]:.2f}</td>' if row['nutrients'] is not None else '<td>—</td>' for key in NUTRIENTS)
            results += f'<tr><td>{escape(row["validated_name"])}</td><td>{statuses[row["status"]]}</td>{values}</tr>'
        title = 'Total du repas' if result['complete'] else 'Sous-total des lignes calculées · repas incomplet'
        values = ''.join(f'<td>{result["subtotal"][key]:.2f}</td>' if result['subtotal'] is not None else '<td>—</td>' for key in NUTRIENTS)
        results += f'<tr><th colspan="2">{title}</th>{values}</tr></table>'
    return f'''<!doctype html><html lang="fr"><meta charset="utf-8"><title>Smart NutriFit · Nutrition</title>
<style>body{{font:16px system-ui;margin:32px auto;padding:0 16px;max-width:1050px;background:#f5f8f5;color:#16251d}}table{{width:100%;border-collapse:collapse;background:white}}td,th{{padding:10px;text-align:left;border-bottom:1px solid #dbe4de}}input,select,button{{font:inherit;padding:8px;max-width:100%}}input{{width:90px}}button{{margin:12px 8px 12px 0}}</style>
<h1>Analyse nutritionnelle</h1><p>Choisissez la fiche correspondant à l’aliment consommé. Les fiches présélectionnées pour le riz, le brocoli et la carotte sont à vérifier selon la cuisson.</p>
<p>Saisissez les grammes de partie comestible. Laissez le champ vide si le poids est inconnu. Saisissez 0 uniquement si la portion n’a pas été consommée. Les poids proviennent de votre saisie. Les fiches indiquant une borne superieure utilisent cette borne pour les lipides.</p>
<p><a href="https://doi.org/10.57745/RDMHWY">Anses · Ciqual 2025</a></p><p role="status">{escape(message)}</p>
<form method="post"><input type="hidden" name="source_hash" value="{digest}"><table><tr><th>Portion</th><th>Référence Ciqual</th><th>Poids saisi (g)</th></tr>{''.join(cells)}</table>
<button name="action" value="calculate">Calculer</button><button name="action" value="save">Calculer et enregistrer</button></form>{results}</html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--validation', type=Path, default=DEFAULT_VALIDATION)
    parser.add_argument('--output', type=Path, default=ROOT / 'results/nutrition/test5')
    parser.add_argument('--demo-salmon-only', action='store_true')
    parser.add_argument('--demo-chicken-only', action='store_true')
    parser.add_argument('--photo-workflow', action='store_true')
    parser.add_argument('--model', type=Path, help='Checkpoint YOLO de segmentation a 104 classes pour le mode photo.')
    parser.add_argument('--device', default='cuda:0')
    parser.add_argument('--port', type=int, default=8767)
    args = parser.parse_args()
    if args.model is not None:
        if not args.photo_workflow:
            parser.error('--model necessite --photo-workflow.')
        checkpoint = args.model if args.model.is_absolute() else ROOT / args.model
        checkpoint = checkpoint.resolve()
        if not checkpoint.is_file() or checkpoint.suffix.lower() != '.pt':
            parser.error(f'Checkpoint YOLO .pt absent ou invalide : {checkpoint}')
        os.environ['SMARTNUTRIFIT_YOLO_MODEL'] = str(checkpoint)
        os.environ['SMARTNUTRIFIT_RECOGNITION'] = 'trained'
    catalog = json.loads((ROOT / 'ciqual_nutrition.json').read_text(encoding='utf-8'))
    photo_route = None
    if args.photo_workflow:
        from smartnutrifit import photo_nutrition
        from smartnutrifit.photo_nutrition import make_photo_workflow, PHOTO_UI_VERSION
        print(f'Interface photo chargee : {photo_nutrition.__file__} | {PHOTO_UI_VERSION}', flush=True)
        photo_route = make_photo_workflow(ROOT, catalog, SUGGESTIONS, args.device, demo_chicken_only=args.demo_chicken_only,
                                         demo_salmon_only=args.demo_salmon_only)
    validation, digest = load_validation(args.validation)
    ingredients = validation['validated_ingredients']

    class Handler(BaseHTTPRequestHandler):
        def page(self, status=200, **kwargs):
            raw = render(ingredients, catalog, digest, **kwargs).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if photo_route and self.path == '/':
                self.send_response(303)
                self.send_header('Location', '/photo')
                self.end_headers()
                return
            if photo_route and (self.path.startswith('/photo') or self.path == '/repere'):
                return photo_route(self, self.path)
            if photo_route and self.path == '/manuel':
                return self.page()
            if self.path != '/':
                return self.send_error(404)
            self.page()

        def do_POST(self):
            if photo_route and self.path.startswith('/photo'):
                return photo_route(self, self.path)
            if self.path not in ('/', '/manuel'):
                return self.send_error(404)
            entries = {}
            try:
                if self.headers.get('Origin') not in (None, f'http://127.0.0.1:{args.port}', f'http://localhost:{args.port}'):
                    raise ValueError('Origine de la requête refusée.')
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 32768:
                    raise ValueError('Taille de formulaire invalide.')
                form = parse_qs(self.rfile.read(length).decode('utf-8'), keep_blank_values=True)
                if form.get('source_hash') != [digest]:
                    raise ValueError('Rechargez le formulaire.')
                for row in ingredients:
                    key = row['id']
                    entries[key] = dict(food_code=form.get(f'food-{key}', [''])[0], grams=form.get(f'grams-{key}', [''])[0])
                result = calculate(ingredients, entries, catalog)
                message = 'Calcul effectué.'
                if form.get('action') == ['save']:
                    path = save_analysis(result, args.validation, digest, catalog, args.output)
                    message = f'Enregistré dans {path}'
                self.page(entries=entries, result=result, message=message)
            except (ValueError, OSError) as error:
                self.page(400, entries=entries, message=str(error))

    with ThreadingHTTPServer(('127.0.0.1', args.port), Handler) as server:
        print(f'http://127.0.0.1:{args.port}/', flush=True)
        server.serve_forever()

if __name__ == '__main__':
    main()
