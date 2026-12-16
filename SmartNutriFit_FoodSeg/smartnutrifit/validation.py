"""Human ingredient decisions; immutable recognition input, append-only exports."""
import copy,hashlib,json,uuid
from datetime import datetime,timezone
from pathlib import Path

def load_review(prediction_path):
    path=Path(prediction_path).resolve(); raw=path.read_bytes(); prediction=json.loads(raw)
    rows=[]
    for x in prediction['visible_ingredients']['instances']:
        rows.append(dict(id=f"detected-{x['id']}",origin='detected',original_name=x['name'],corrected_name=x['name'],decision='pending',original_prediction=copy.deepcopy(x),segmentation_source='original_prediction',note=''))
    return dict(schema_version='1.0',source_prediction=str(path),source_sha256=hashlib.sha256(raw).hexdigest(),image=prediction['image'],global_dish_original=prediction['global_dish'],ingredients=rows,history=[])

def apply_action(review, action, ingredient_id=None, name=None, note=''):
    r=copy.deepcopy(review)
    if action not in ['confirm','modify','delete','add']: raise ValueError('Unknown action')
    if action in ['modify','add']:
        if not isinstance(name,str) or not name.strip() or len(name.strip())>120: raise ValueError('Name required (1..120 characters)')
        name=name.strip()
    if not isinstance(note,str) or len(note)>2000: raise ValueError('Invalid note')
    if action=='add':
        ingredient_id='manual-'+uuid.uuid4().hex
        r['ingredients'].append(dict(id=ingredient_id,origin='manual',original_name=None,corrected_name=name,decision='added',original_prediction=None,segmentation_source=None,note=note))
    else:
        row=next((x for x in r['ingredients'] if x['id']==ingredient_id),None)
        if row is None: raise ValueError('Ingredient not found')
        row['decision']={'confirm':'confirmed','modify':'modified','delete':'deleted'}[action]
        if action=='modify': row['corrected_name']=name
        row['note']=note
    r['history'].append(dict(timestamp=datetime.now(timezone.utc).isoformat(),action=action,ingredient_id=ingredient_id,name=name,note=note))
    return r

def save_review(review, output_directory):
    r=copy.deepcopy(review)
    source=Path(r['source_prediction'])
    if hashlib.sha256(source.read_bytes()).hexdigest()!=r['source_sha256']: raise ValueError('Source prediction changed')
    pending=[x['id'] for x in r['ingredients'] if x['decision']=='pending']
    if pending: raise ValueError('Confirm, modify or delete every ingredient before saving')
    r['validated_ingredients']=[copy.deepcopy(x) for x in r['ingredients'] if x['decision']!='deleted']
    r['saved_at']=datetime.now(timezone.utc).isoformat(); r['status']='validated'
    r['limitations']=['Human name decisions do not change or validate masks.', 'Manually added ingredients have no segmentation.', 'Global dish remains an unvalidated original hypothesis.']
    out=Path(output_directory);out.mkdir(parents=True,exist_ok=True)
    path=out/('validated_'+uuid.uuid4().hex+'.json')
    with path.open('x',encoding='utf-8') as f: json.dump(r,f,indent=2,ensure_ascii=False,allow_nan=False)
    return path
