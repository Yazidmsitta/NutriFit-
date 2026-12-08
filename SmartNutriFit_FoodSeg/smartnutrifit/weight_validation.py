"""Independent weight benchmark using immutable nutrition exports as inputs."""
from contextlib import closing
import json
import math
import sqlite3
from pathlib import Path
from statistics import mean

PARTITIONS = ('calibration', 'validation', 'test')


def load_export(path):
    data = json.loads(Path(path).read_bytes())
    portions = []
    for row, meta in zip(data['rows'], data['portions'], strict=True):
        portions.append(dict(id=row['ingredient_id'], name=row['validated_name'],
                             original_name=row.get('original_name'), predicted=meta.get('allocation_g'),
                             used=row.get('weight_g'), source=row.get('weight_source'),
                             preparation=meta.get('preparation') or '',
                             service_status=meta.get('service_context', {}).get('status', 'served')))
    return dict(sha=data['photo_sha256'], predicted=data['foodcnn'].get('grams'), portions=portions)


def weight(value):
    if value is None or str(value).strip() == '':
        return None
    value = float(str(value).replace(',', '.'))
    if not math.isfinite(value) or value < 0:
        raise ValueError('Poids attendu : nombre positif ou nul et fini.')
    return value


def save_view(database, view):
    if not view['meal'].strip() or not view['photo'].strip() or view['partition'] not in PARTITIONS:
        raise ValueError('Repas, nom de photo et partition valides requis.')
    ids = [p['reference_id'] for p in view['portions']]
    if any(not key.strip() for key in ids) or len(set(ids)) != len(ids):
        raise ValueError('Les identifiants de portion doivent être distincts dans une vue.')
    with closing(sqlite3.connect(database)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS views (sha TEXT PRIMARY KEY, meal TEXT, partition TEXT, payload TEXT)')
        db.execute('BEGIN IMMEDIATE')
        existing = db.execute('SELECT meal, partition, payload FROM views WHERE sha=?', (view['sha'],)).fetchone()
        if existing and existing[:2] != (view['meal'], view['partition']):
            raise ValueError('Cette photo appartient déjà à un autre repas ou à une autre partition.')
        if existing and json.loads(existing[2])['source_export'] != view['source_export']:
            raise ValueError('Cette photo a déjà un autre export de référence.')
        partitions = db.execute('SELECT DISTINCT partition FROM views WHERE meal=?', (view['meal'],)).fetchall()
        if any(p != view['partition'] for p, in partitions):
            raise ValueError('Toutes les vues du repas doivent rester dans la même partition.')
        db.execute('INSERT OR REPLACE INTO views VALUES (?,?,?,?)',
                   (view['sha'], view['meal'], view['partition'], json.dumps(view, ensure_ascii=False, allow_nan=False)))


def load_views(database):
    if not Path(database).exists():
        return []
    with closing(sqlite3.connect(database)) as db, db:
        return [json.loads(row[0]) for row in db.execute('SELECT payload FROM views ORDER BY meal, sha')]


def error(predicted, actual):
    if predicted is None or actual is None:
        return None
    signed = predicted - actual
    return dict(bias_g=signed, absolute_g=abs(signed),
                relative_pct=100 * abs(signed) / actual if actual > 0 else None)


def report(views):
    result = {}
    for partition in PARTITIONS:
        meals = {}
        for view in views:
            if view['partition'] == partition:
                meals.setdefault(view['meal'], []).append(view)
        detail, meal_errors, portion_errors = [], [], []
        for meal, items in meals.items():
            totals, portions, ranges = [], {}, {}
            view_details = []
            for view in items:
                rows = view['portions']
                actual = view.get('actual')
                if actual is None and view.get('complete_weighing') and rows and all(p['actual'] is not None for p in rows):
                    actual = sum(p['actual'] for p in rows)
                total_error = error(view['predicted'], actual)
                if total_error:
                    totals.append(total_error)
                row_errors = []
                for p in rows:
                    key = p['reference_id']
                    e = error(p['predicted'], p['actual'])
                    if e:
                        portions.setdefault(key, []).append(e)
                    if p['predicted'] is not None:
                        ranges.setdefault(key, []).append(p['predicted'])
                    row_errors.append(dict(**p, error=e))
                view_details.append(dict(photo=view['photo'], predicted=view['predicted'], actual=actual,
                                         error=total_error, portions=row_errors))
            if totals:
                meal_errors.append({k: mean(e[k] for e in totals) for k in ('absolute_g','bias_g')})
            if portions:
                portion_errors.append({k: mean(mean(e[k] for e in es) for es in portions.values())
                                       for k in ('absolute_g','bias_g')})
            predictions = [v['predicted'] for v in items if v['predicted'] is not None]
            detail.append(dict(meal=meal, views=view_details,
                               total_range_g=max(predictions)-min(predictions) if len(predictions)>1 else None,
                               portion_range_g={key:max(xs)-min(xs) for key,xs in ranges.items() if len(xs)>1}))
        result[partition] = dict(meals=len(meals), views=sum(map(len, meals.values())),
                                 evaluable_meals=len(meal_errors),
                                 evaluable_views=sum(v['error'] is not None for d in detail for v in d['views']),
                                 evaluable_portions=sum(p['error'] is not None for d in detail for v in d['views'] for p in v['portions']),
                                 missed_portions=sum(p['predicted'] is None and p['actual'] is not None for d in detail for v in d['views'] for p in v['portions']),
                                 mae_g=mean(e['absolute_g'] for e in meal_errors) if meal_errors else None,
                                 bias_g=mean(e['bias_g'] for e in meal_errors) if meal_errors else None,
                                 portion_mae_g=mean(e['absolute_g'] for e in portion_errors) if portion_errors else None,
                                 portion_bias_g=mean(e['bias_g'] for e in portion_errors) if portion_errors else None,
                                 detail=detail)
    return result
