"""Calculate nutrition from validated ingredients and user-entered edible weights."""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
import hashlib
import json
import uuid

NUTRIENTS = ('kcal', 'protein_g', 'carbs_g', 'fat_g')

def load_validation(path):
    raw = Path(path).read_bytes()
    data = json.loads(raw)
    if data.get('status') == 'portion_review_pending':
        data['validated_ingredients'] = [
            dict(id=p['id'], corrected_name=p['name'], original_name=p['name'])
            for p in data['portions']
        ]
        return data, hashlib.sha256(raw).hexdigest()
    if data.get('status') != 'validated' or not isinstance(data.get('validated_ingredients'), list):
        raise ValueError('Fichier de validation incomplet.')
    if any('TEST AUTOMATISE' in str(row.get('note', '')).upper() for row in data.get('ingredients', [])):
        raise ValueError('Export de démonstration exclu.')
    return data, hashlib.sha256(raw).hexdigest()

def calculate(ingredients, entries, catalog):
    rows = []
    subtotal = {key: Decimal(0) for key in NUTRIENTS}
    for ingredient in ingredients:
        entry = entries.get(ingredient['id'], {})
        code = entry.get('food_code') or None
        food = catalog['foods'].get(code)
        if code and food is None:
            raise ValueError('Référence Ciqual inconnue.')
        entered = str(entry.get('grams', '')).strip().replace(',', '.')
        grams = None
        if entered:
            try:
                grams = Decimal(entered)
            except InvalidOperation as error:
                raise ValueError('Poids invalide.') from error
            if not grams.is_finite() or not 0 <= grams <= 100000 or grams.as_tuple().exponent < -6:
                raise ValueError('Saisir un poids entre 0 et 100 000 g, avec au plus six décimales.')
        nutrients = None
        if grams == 0:
            status = 'not_consumed'
            nutrients = {key: 0.0 for key in NUTRIENTS}
        elif food and grams is not None:
            status = 'calculated'
            values = {key: Decimal(str(food['per_100g'][key])) * grams / 100 for key in NUTRIENTS}
            for key in NUTRIENTS:
                subtotal[key] += values[key]
            nutrients = {key: float(value) for key, value in values.items()}
        else:
            status = 'missing_reference' if food is None else 'missing_weight'
        rows.append(dict(ingredient_id=ingredient['id'], original_name=ingredient.get('original_name'),
                         validated_name=ingredient['corrected_name'], food_code=code, reference=food,
                         weight_g=float(grams) if grams is not None else None,
                         weight_source=entry.get('weight_source', 'user_entered') if grams is not None else None, status=status, nutrients=nutrients))
    complete = bool(rows) and all(row['nutrients'] is not None for row in rows)
    known = any(row['nutrients'] is not None for row in rows)
    partial = {key: float(value) for key, value in subtotal.items()} if known else None
    return dict(rows=rows, complete=complete, subtotal=partial, meal_totals=partial if complete else None)

def save_analysis(result, validation_path, validation_hash, catalog, directory):
    _, current_hash = load_validation(validation_path)
    if current_hash != validation_hash:
        raise ValueError('La validation source a changé. Rechargez la page.')
    payload = dict(schema_version='1.0', created_at=datetime.now(timezone.utc).isoformat(),
                   source_validation=str(Path(validation_path).resolve()), source_validation_sha256=validation_hash,
                   composition_source={key: value for key, value in catalog.items() if key != 'foods'}, **result)
    data = json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=2)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f'nutrition_{uuid.uuid4().hex}.json'
    with path.open('x', encoding='utf-8') as stream:
        stream.write(data)
    return path
