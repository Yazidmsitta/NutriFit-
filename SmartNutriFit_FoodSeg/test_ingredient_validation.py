"""Integration checks against running localhost UI. Exports are test examples, not user approval."""
import urllib.request,json,hashlib
from pathlib import Path
BASE='http://127.0.0.1:8765'
def api(path,data=None):
 raw=json.dumps(data).encode() if data is not None else None
 req=urllib.request.Request(BASE+path,data=raw,headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req) as response:return json.load(response)
notes='TEST AUTOMATISE : exemple de correction, pas une validation utilisateur.'
checks=[]
for meal in api('/meals')['meals']:
 source=Path('results/pipeline_v1')/meal/'predictions.json';before=hashlib.sha256(source.read_bytes()).hexdigest()
 state=api('/open',dict(meal=meal))
 try:api('/save',dict(meal=meal,revision=state['revision']))
 except urllib.error.HTTPError as error:assert error.code==400
 else:raise AssertionError('Pending review saved')
 for row in list(state['review']['ingredients']):
  action='confirm';name=None
  if meal=='test3' and row['original_name']=='cucumber':action='modify';name='avocado'
  elif row['original_name'] in ['fish','lemon'] or (meal=='test3' and row['original_name']=='broccoli'):action='delete'
  state=api('/action',dict(meal=meal,revision=state['revision'],action=action,ingredient_id=row['id'],name=name,note=notes))
 state=api('/action',dict(meal=meal,revision=state['revision'],action='add',name='ingredient_demo',note=notes))
 added=state['review']['ingredients'][-1]
 assert added['original_prediction'] is None and added['segmentation_source'] is None
 state=api('/action',dict(meal=meal,revision=state['revision'],action='delete',ingredient_id=added['id'],note=notes))
 saved=api('/save',dict(meal=meal,revision=state['revision']))
 result=json.loads(Path(saved['path']).read_text(encoding='utf-8'))
 assert result['status']=='validated' and not any(x['decision']=='pending' for x in result['ingredients'])
 assert not any(x['decision']=='deleted' for x in result['validated_ingredients'])
 assert hashlib.sha256(source.read_bytes()).hexdigest()==before
 if meal=='test3':
  row=next(x for x in result['ingredients'] if x['original_name']=='cucumber');assert row['corrected_name']=='avocado' and row['original_prediction']['name']=='cucumber'
 checks.append(dict(meal=meal,path=saved['path'],source_unchanged=True,example_only=True))
 print(meal,'confirm/modify/delete/add/save checked',flush=True)
with urllib.request.urlopen(BASE+'/') as response:assert 'Validation des ingrédients' in response.read().decode()
with urllib.request.urlopen(BASE+'/image?meal=test3') as response:assert response.headers['Content-Type']=='image/png'
Path('results/ingredient_validation/integration_checks.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
print('4 HTTP integration checks passed; HTML and image served. No browser interaction claimed.')
