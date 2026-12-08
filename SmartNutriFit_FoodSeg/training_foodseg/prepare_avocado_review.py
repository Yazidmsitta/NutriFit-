"""Prepare the local avocado review page and initial CSV without editing annotations."""
import csv
from html import escape
import json
import os
from pathlib import Path
from urllib.parse import quote

import yaml

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT/'training_foodseg/runs/dataset_audit/avocado_inspection'
FIELDS = ['nom_fichier', 'nombre_polygones_avocado', 'statut_initial',
          'probleme_potentiel', 'correction_proposee', 'decision_humaine']
OBSERVATIONS = {
    'foodseg_3440.png': ('Vérifier l’identité des morceaux jaunes et les éventuelles zones d’avocat non annotées.',
                         'Après identification visuelle, compléter uniquement les zones confirmées comme avocat.'),
    'foodseg_83.png': ('Vérifier si la préparation verte sous le saumon est de l’avocat.',
                       'Confirmer la préparation avant de proposer un contour supplémentaire.'),
    'foodseg_1750.png': ('Vérifier si la région annotée correspond réellement à de l’avocat ou à un morceau de pomme verte.',
                         'Confirmer l’identité de l’aliment avant toute proposition de reclassement.'),
}


def main():
    data = ROOT/'training_foodseg/foodseg103_yolo_v2'
    config = yaml.safe_load((data/'data.yaml').read_text(encoding='utf-8'))
    classes = [int(key) for key, value in config['names'].items() if value.strip().lower() == 'avocado']
    if len(classes) != 1:
        raise ValueError('Classe avocado absente ou ambiguë.')
    index = json.loads((FOLDER/'index.json').read_bytes())
    if classes[0] != index['class_id']:
        raise ValueError('Classe de l’index différente du dataset.')
    originals = {}
    for label in sorted((data/'labels/train').glob('*.txt')):
        count = sum(int(line.split()[0]) == classes[0] for line in label.read_text().splitlines() if line.strip())
        if count:
            originals[label.stem] = count
    assert len(originals) == len(index['images']) == 38
    csv_path = FOLDER/'avocado_review.csv'
    html_path = FOLDER/'avocado_review.html'
    for destination in (csv_path, html_path):
        if destination.exists():
            raise FileExistsError(f'Fichier de revue à conserver : {destination}')
    rows, cards = [], []
    for number, item in enumerate(index['images']):
        original = Path(item['image'])
        annotated = Path(item['annotated'])
        if not original.is_file() or not annotated.is_file():
            raise FileNotFoundError(original if not original.is_file() else annotated)
        assert originals[original.stem] == item['regions']
        problem, correction = OBSERVATIONS.get(original.name, ('', ''))
        row = dict(zip(FIELDS, (original.name, item['regions'], 'a_verifier', problem, correction, 'en_attente')))
        rows.append(row)
        images = []
        for title, path in (('Original', original), ('Annotations avocado', annotated)):
            relative = quote(os.path.relpath(path, FOLDER).replace(os.sep, '/'), safe='/')
            images.append(f'<figure><figcaption>{title}</figcaption><a href="{relative}" target="_blank" rel="noopener"><img src="{relative}" alt="{escape(title+" "+original.name)}" loading="lazy"></a></figure>')
        cards.append(f"""<article data-row="{number}">
<h2>{escape(original.name)}</h2><p>{item['regions']} polygone(s) avocado</p>
<div class="images">{''.join(images)}</div>
<div class="notes">
<label>Statut<select data-field="statut_initial"><option value="a_verifier">À vérifier</option><option value="verifie">Vérifié</option></select></label>
<label>Décision humaine<select data-field="decision_humaine"><option value="en_attente">En attente</option><option value="conserver">Conserver</option><option value="corriger">À corriger</option><option value="rejeter">Rejeter</option><option value="incertain">Incertain</option></select></label>
<label>Problème potentiel<textarea data-field="probleme_potentiel" rows="3">{escape(problem)}</textarea></label>
<label>Correction proposée<textarea data-field="correction_proposee" rows="3">{escape(correction)}</textarea></label>
</div></article>""")
    content = r"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Smart NutriFit — Revue des avocats</title>
<style>
*{box-sizing:border-box}body{font:16px system-ui,sans-serif;background:#edf5f0;color:#16392c;margin:0}
header,main{max-width:1450px;margin:auto;padding:1.2rem}
h1{font-size:clamp(1.6rem,4vw,2.5rem);margin:.3rem 0}
p{line-height:1.5}button{background:#087750;color:white;border:0;border-radius:9px;padding:.8rem 1rem;font:inherit;font-weight:650;cursor:pointer}
button:hover{background:#065c3d}button:focus-visible,a:focus-visible,select:focus-visible,textarea:focus-visible{outline:3px solid #087750;outline-offset:3px}
.toolbar{position:sticky;top:0;z-index:1;padding:.75rem 1.2rem;background:#fffffff2;border-bottom:1px solid #c4dccc;display:flex;align-items:center;gap:1rem;flex-wrap:wrap}
article{background:white;border:1px solid #d6e4db;border-radius:16px;padding:1.2rem;margin-bottom:1.5rem;box-shadow:0 6px 24px #17452e0a}
h2{margin:.2rem 0;font-size:1.2rem}.images{display:grid;grid-template-columns:1fr 1fr;gap:1rem}
figure{margin:0;min-width:0}figcaption{font-weight:650;padding:.5rem 0}
img{width:100%;height:clamp(250px,45vw,580px);object-fit:contain;background:#f6f8f6;border-radius:8px}
.notes{display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin-top:1rem}label{display:grid;gap:.4rem}
textarea,select{width:100%;font:inherit;padding:.6rem;border:1px solid #9fb7a7;border-radius:7px}textarea{resize:vertical}
@media(max-width:700px){.images,.notes{grid-template-columns:1fr}header,main{padding:.8rem}}
</style></head><body>
<header><h1>Revue des annotations d’avocat</h1>
<p>38 images d’entraînement, 57 polygones. Cliquez sur une image pour l’ouvrir à sa résolution disponible. Les contours roses délimitent les annotations avocado.</p>
<p><strong>Les saisies restent dans cet onglet et ne sont pas enregistrées automatiquement.</strong> Exportez le CSV avant de fermer. Au rechargement, la page reprend les observations initiales. Le CSV téléchargé conserve vos décisions pour consultation.</p></header>
<div class="toolbar"><button type="button" id="export">Exporter mes décisions en CSV</button><span id="feedback" role="status">38 décisions en attente</span></div>
<main>__CARDS__</main>
<script>
const rows=__ROWS__;
const fields=__FIELDS__;
let dirty=false;
const cards=[...document.querySelectorAll('article[data-row]')];
cards.forEach(card=>card.addEventListener('input',()=>{
  dirty=true;
  const pending=cards.filter(c=>c.querySelector('[data-field="decision_humaine"]').value==='en_attente').length;
  document.getElementById('feedback').textContent=pending+' décision(s) en attente. Modifications à exporter.';
}));
function csvCell(value){
  return '"'+String(value).replaceAll('"','""')+'"';
}
document.getElementById('export').onclick=()=>{
  const updated=rows.map((row,index)=>{
    const result={...row};
    cards[index].querySelectorAll('[data-field]').forEach(input=>{result[input.dataset.field]=input.value;});
    return result;
  });
  const csv=[fields.map(csvCell).join(','),...updated.map(row=>fields.map(key=>csvCell(row[key])).join(','))].join('\r\n')+'\r\n';
  const blob=new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'});
  const url=URL.createObjectURL(blob);
  const link=document.createElement('a');
  link.href=url;
  link.download='avocado_review_decisions_'+new Date().toISOString().replaceAll(':','-')+'.csv';
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),60000);
  dirty=false;
  document.getElementById('feedback').textContent='Téléchargement CSV demandé. Vérifiez le fichier dans vos téléchargements.';
};
window.addEventListener('beforeunload',event=>{if(dirty){event.preventDefault();event.returnValue='';}});
</script></body></html>"""
    content = content.replace('__CARDS__', '\n'.join(cards)).replace('__ROWS__', json.dumps(rows, ensure_ascii=False).replace('<', '\\u003c')).replace('__FIELDS__', json.dumps(FIELDS))
    with csv_path.open('x', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    with html_path.open('x', encoding='utf-8') as stream:
        stream.write(content)
    with csv_path.open(encoding='utf-8-sig', newline='') as stream:
        saved=list(csv.DictReader(stream))
    assert len(saved)==38 and sum(int(r['nombre_polygones_avocado']) for r in saved)==57
    assert content.count('<article data-row=')==38 and content.count('<img ')==76
    assert all(r['statut_initial']=='a_verifier' and r['decision_humaine']=='en_attente' for r in saved)
    assert {r['nom_fichier'] for r in saved if r['probleme_potentiel']} == set(OBSERVATIONS)
    print('Vérifié : 38 fiches, 76 images référencées présentes, 57 polygones, trois observations préremplies.')
    print(html_path.resolve())
    print(csv_path.resolve())


if __name__ == '__main__':
    main()
