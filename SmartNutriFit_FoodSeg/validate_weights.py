"""Serve the local weight benchmark separately from the nutrition application."""
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from smartnutrifit.weight_validation import PARTITIONS, load_export, load_views, report, save_view, weight

ROOT = Path(__file__).resolve().parent
EXPORTS = ROOT / 'results/nutrition/photo'
DATA = ROOT / 'results/weight_validation'
DATABASE = DATA / 'views.sqlite3'


def fmt(value):
    return '—' if value is None else f'{value:.2f}'


def sources():
    return {p.relative_to(EXPORTS).as_posix(): p for p in EXPORTS.glob('*/nutrition_*.json')}


def form_html(source, view, existing):
    saved = existing or {}
    prior = {p['id']: p for p in saved.get('portions', []) if p['id'] is not None}
    rows = []
    for i, p in enumerate(view['portions']):
        old = prior.get(p['id'], {})
        rows.append(f"""<tr><td>{escape(p['name'])} <small>{escape(p['original_name'] or '')}</small></td>
<td>{fmt(p['predicted'])}</td><td>{fmt(p['used'])} · {escape(p['source'] or 'inconnue')}</td>
<td><input name="prep{i}" aria-label="Préparation" value="{escape(old.get('preparation', p['preparation']))}"></td>
<td><input name="ref{i}" aria-label="Identifiant portion" required value="{escape(old.get('reference_id', p['id']))}"></td>
<td><input name="actual{i}" aria-label="Poids mesuré" inputmode="decimal" value="{escape(str(old['actual'])) if old.get('actual') is not None else ''}"></td></tr>""")
    partitions = ''.join(f'<option {"selected" if x==saved.get("partition") else ""}>{x}</option>' for x in PARTITIONS)
    missed = '\n'.join('|'.join([p['reference_id'], p['name'], p['preparation'],
                                  str(p['actual']) if p['actual'] is not None else ''])
                       for p in saved.get('portions', []) if p['id'] is None)
    return f"""<h2>Pesées de validation</h2><p>Total FoodCNN · {fmt(view['predicted'])} g</p>
<form method="post"><input type="hidden" name="source" value="{escape(source)}">
<p><label>Nom original de la photo <input name="photo" required value="{escape(saved.get('photo', ''))}"></label>
<label>Identifiant du repas <input name="meal" required value="{escape(saved.get('meal', ''))}"></label>
<label>Partition <select name="partition">{partitions}</select></label></p>
<table><thead><tr><th>Aliment</th><th>Répartition YOLO (g)</th><th>Utilisé (g) et source</th><th>Préparation</th><th>ID stable</th><th>Mesuré (g)</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<p><label>Portions manquées, une par ligne au format ID|aliment|préparation|grammes<br>
<textarea name="missed" rows="3" cols="66">{escape(missed)}</textarea></label></p>
<p><label>Total réel pesé séparément (g) <input name="total" inputmode="decimal" value="{escape(str(saved['actual'])) if saved.get('actual') is not None else ''}"></label>
<label><input type="checkbox" name="complete" {"checked" if saved.get('complete_weighing') else ""}> Toutes les portions comestibles sont listées et pesées</label></p>
<button>Enregistrer la vue</button></form>"""


def report_html(data):
    sections = []
    for partition, summary in data.items():
        lines = [f"<p>{summary['meals']} repas · {summary['views']} vues · "
                 f"{summary['evaluable_meals']} repas et {summary['evaluable_views']} vues évaluables pour le total · "
                 f"{summary['evaluable_portions']} comparaisons par portion · {summary['missed_portions']} portions manquées pesées</p>",
                 f"<p>Total FoodCNN · MAE {fmt(summary['mae_g'])} g · biais {fmt(summary['bias_g'])} g</p>",
                 f"<p>Répartition YOLO · MAE {fmt(summary['portion_mae_g'])} g · biais {fmt(summary['portion_bias_g'])} g</p>"]
        for meal in summary['detail']:
            lines.append(f"<h4>{escape(meal['meal'])}</h4><p>Écart max−min du total · {fmt(meal['total_range_g'])} g</p>")
            for key, span in meal['portion_range_g'].items():
                lines.append(f'<p>{escape(key)} · variation {fmt(span)} g</p>')
            for view in meal['views']:
                lines.append(f"<p><strong>{escape(view['photo'])}</strong> · total estimé {fmt(view['predicted'])} g"
                             f" · réel {fmt(view['actual'])} g · {format_error(view['error'])}</p><ul>")
                for p in view['portions']:
                    lines.append(f"<li>{escape(p['name'])} · {escape(p['reference_id'])} · estimé "
                                 f"{fmt(p['predicted'])} g · réel {fmt(p['actual'])} g · {format_error(p['error'])}</li>")
                lines.append('</ul>')
        sections.append(f'<h3>{partition}</h3>' + ''.join(lines))
    return '<h2>Rapport par partition</h2><p><a href="/rapport.json" download>Exporter le rapport JSON</a></p>' + ''.join(sections)


def format_error(value):
    if value is None:
        return 'Écart indisponible'
    return (f"erreur absolue {fmt(value['absolute_g'])} g · "
            f"erreur relative {fmt(value['relative_pct'])} % · écart signé {fmt(value['bias_g'])} g")


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, mime='text/html; charset=utf-8'):
        data = body.encode()
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def page(self, source='', notice='', status=200):
        exports = sources()
        views = load_views(DATABASE)
        options = ''.join(f'<option {"selected" if key == source else ""}>{escape(key)}</option>'
                          for key in sorted(exports, key=lambda k: exports[k].stat().st_mtime_ns, reverse=True))
        form = ''
        if source in exports:
            snapshot = load_export(exports[source])
            existing = next((v for v in views if v['sha'] == snapshot['sha']), None)
            if existing and existing['source_export'] != source:
                form = '<p>Cette photo a déjà une analyse de référence dans le banc. Rouvrez cet export pour modifier ses pesées.</p>'
            else:
                form = form_html(source, snapshot, existing)
        self.send(status, f"""<!doctype html><html lang="fr"><meta charset="utf-8"><title>Smart NutriFit · Validation des poids</title>
<style>body{{font:16px system-ui;margin:2rem auto;max-width:1150px;padding:0 1rem}}td,th{{padding:.45rem;text-align:left}}input{{max-width:12rem}}select{{max-width:95%}}</style>
<h1>Validation des poids</h1><p role="status">{escape(notice)}</p>
<p>Choisissez une analyse nutritionnelle enregistrée. Les pesées restent dans le banc de validation.</p>
<form method="get"><label>Analyse <select name="source"><option value="">Sélectionner</option>{options}</select></label>
<button>Importer</button></form>{form}{report_html(report(views))}</html>""")

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == '/rapport.json':
            return self.send(200, json.dumps(report(load_views(DATABASE)), ensure_ascii=False, indent=2),
                             'application/json; charset=utf-8')
        if url.path != '/':
            return self.send_error(404)
        source = parse_qs(url.query).get('source', [''])[0]
        return self.page(source)

    def do_POST(self):
        if self.path != '/':
            return self.send_error(404)
        source = ''
        try:
            if self.headers.get('Origin') not in (None, 'http://127.0.0.1:8769', 'http://localhost:8769'):
                raise ValueError('Origine refusée.')
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 65536:
                raise ValueError('Formulaire trop volumineux ou vide.')
            data = {key: values[0] for key, values in parse_qs(self.rfile.read(size).decode(),
                                                              keep_blank_values=True).items()}
            source = data['source']
            snapshot = load_export(sources()[source])
            existing = next((v for v in load_views(DATABASE) if v['sha'] == snapshot['sha']), None)
            if existing and existing['source_export'] != source:
                raise ValueError('Cette photo a déjà un autre export de référence.')
            for i, p in enumerate(snapshot['portions']):
                p.update(reference_id=data[f'ref{i}'].strip(), preparation=data[f'prep{i}'].strip(),
                         actual=weight(data[f'actual{i}']))
            for line in data.get('missed', '').splitlines():
                if not line.strip():
                    continue
                ref, name, prep, grams = (part.strip() for part in line.split('|'))
                if not name:
                    raise ValueError('Nom requis pour une portion manquée.')
                snapshot['portions'].append(dict(id=None, reference_id=ref, name=name, preparation=prep,
                                                 predicted=None, used=None, source=None, actual=weight(grams)))
            snapshot.update(meal=data['meal'].strip(), photo=data['photo'].strip(),
                            partition=data['partition'], actual=weight(data.get('total')),
                            complete_weighing='complete' in data, source_export=source)
            save_view(DATABASE, snapshot)
        except (KeyError, ValueError, OSError) as exc:
            return self.page(source, str(exc), 400)
        return self.page(source, 'Vue enregistrée dans le banc de validation.')


if __name__ == '__main__':
    DATA.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1', 8769), Handler) as server:
        print('http://127.0.0.1:8769', flush=True)
        server.serve_forever()
