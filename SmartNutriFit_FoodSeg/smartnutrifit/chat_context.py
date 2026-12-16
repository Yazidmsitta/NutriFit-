"""Read-only, minimal nutrition context. Never recomputes or alters a meal."""
from copy import deepcopy
import hashlib
import json


def build_context(result, metrics, meal_mass, *, hypotheses=None, display_name=None,
                  duplicates=(), overlaps=(), demo_chicken=False, demo_salmon=False,
                  composition=None):
    hypotheses = hypotheses or {}
    display_name = display_name or (lambda name: name)
    portions = []
    for row, meta in zip(result['rows'], metrics, strict=True):
        reference = row.get('reference') or {}
        portions.append(dict(
            id=row['ingredient_id'], name=display_name(row['validated_name']),
            class_name=row['validated_name'], original_names=row.get('original_name'),
            name_differs_from_original=(row.get('original_name') is not None and
                                        row['original_name'] != row['validated_name']),
            class_id=meta.get('class_id'), preparation=meta.get('preparation') or None,
            grams=row.get('weight_g'), weight_source=row.get('weight_source'),
            allocation_g=meta.get('allocation_g'), status=row['status'],
            nutrients=deepcopy(row.get('nutrients')), needs_class_review=meta.get('needs_class_review', False),
            service_status=meta.get('service_context', {}).get('status', 'served'),
            ciqual=dict(code=row.get('food_code'), label=reference.get('label'),
                        per_100g=deepcopy(reference.get('per_100g')),
                        upper_bound_nutrients=deepcopy(reference.get('upper_bound_nutrients', [])),
                        hypothesis=hypotheses.get(row.get('food_code'), ''))))
    context = dict(schema_version='1.0', units=dict(grams='g', kcal='kcal', protein_g='g', carbs_g='g', fat_g='g'),
                   experimental_estimate=True, analysis_status=result.get('analysis_status'),
                   complete=bool(result.get('complete')), portions=portions,
                   foodcnn_global_grams=meal_mass.get('grams'),
                   foodcnn_available=meal_mass.get('grams') is not None,
                   subtotal=deepcopy(result.get('subtotal')), meal_totals=deepcopy(result.get('meal_totals')),
                   warnings=deepcopy(result.get('reliability_warnings', [])),
                   possible_duplicates=[{k: deepcopy(d[k]) for k in
                       ('first', 'second', 'iou', 'ignored_class', 'excluded_from_calculation', 'rule') if k in d}
                       for d in duplicates],
                   overlaps=[{k: deepcopy(d[k]) for k in ('first', 'second', 'iou') if k in d} for d in overlaps],
                   demonstration_assumptions=dict(chicken_only=demo_chicken, salmon_only=demo_salmon),
                   composition={k: (composition or {}).get(k) for k in ('source', 'doi')})
    # Also rejects NaN/Infinity instead of passing invalid values to a provider.
    json.dumps(context, allow_nan=False)
    return context


def context_revision(context):
    raw = json.dumps(context, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()
