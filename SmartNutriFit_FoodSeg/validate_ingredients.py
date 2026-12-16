"""Local ingredient review UI: standard library only; bind localhost."""
import argparse,json,threading
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from smartnutrifit.validation import load_review,apply_action,save_review
ROOT=Path(__file__).resolve().parent
HTML='''<!doctype html><meta charset="utf-8"><title>Smart NutriFit — Validation</title>
<style>body{font:16px system-ui;max-width:1100px;margin:30px auto;background:#f4f7f5}button,input,select{font:inherit;padding:8px;margin:4px}img{max-width:100%;max-height:420px}article{background:white;padding:12px;margin:10px 0;border-radius:10px}.error{color:#a21b1b}</style>
<h1>Validation des ingrédients</h1><p>Les noms corrigés ne modifient pas les masques. Aucun calcul nutritionnel. L'hypothèse de plat reste indépendante.</p>
<select id="meal"></select><button id="open">Ouvrir / réinitialiser</button><p id="message" role="status"></p><img id="photo"><h2 id="dish"></h2><div id="rows"></div>
<h2>Ajouter un ingrédient absent</h2><input id="newname" placeholder="Nom de l'ingrédient"><button id="add">Ajouter sans masque</button><p>Un ajout manuel ne possède ni score ni segmentation.</p><button id="save">Enregistrer la validation</button>
<script>
let revision=0;const $=x=>document.getElementById(x);async function api(url,data){let r=await fetch(url,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{});let d=await r.json();if(!r.ok)throw Error(d.error);return d}
function msg(s){$('message').textContent=s}function render(d){revision=d.revision;$('rows').replaceChildren();$('photo').src='/image?meal='+encodeURIComponent($('meal').value);$('dish').textContent='Plat proposé (non validé) : '+d.review.global_dish_original.proposal.name;
for(let row of d.review.ingredients){let box=document.createElement('article'),title=document.createElement('p');title.textContent='Original : '+(row.original_name??'ajout manuel')+' | décision : '+row.decision;box.append(title);let input=document.createElement('input');input.value=row.corrected_name;input.setAttribute('aria-label','Nom corrigé');box.append(input);let note=document.createElement('input');note.value=row.note;note.placeholder='Note facultative';box.append(note);
for(let [label,action] of [['Confirmer','confirm'],['Modifier','modify'],['Supprimer','delete']]){let b=document.createElement('button');b.textContent=label;b.onclick=()=>perform({action,ingredient_id:row.id,name:input.value,note:note.value});box.append(b)}$('rows').append(box)}}
async function perform(data){try{render(await api('/action',{meal:$('meal').value,revision,...data}));msg('Décision appliquée, pas encore enregistrée.')}catch(e){msg(e.message)}}
$('open').onclick=async()=>{if(!confirm('Ouvrir cette photo réinitialise ses décisions non enregistrées. Continuer ?'))return;try{render(await api('/open',{meal:$('meal').value}));msg('Toutes les régions doivent être examinées avant enregistrement.')}catch(e){msg(e.message)}};
$('add').onclick=()=>perform({action:'add',name:$('newname').value});$('save').onclick=async()=>{try{let d=await api('/save',{meal:$('meal').value,revision});msg('Enregistré : '+d.path)}catch(e){msg(e.message)}};
$('meal').onchange=()=>{revision=-1;msg('Cliquer sur Ouvrir pour examiner cette photo.');$('rows').replaceChildren();$('photo').removeAttribute('src');$('dish').textContent=''};
api('/meals').then(d=>{for(let n of d.meals){let o=document.createElement('option');o.value=n;o.textContent=n;$('meal').append(o)}}).catch(e=>msg(e.message));
</script>'''

def main():
 p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);p.add_argument('--predictions-root',type=Path,default=ROOT/'results/pipeline_v1');p.add_argument('--output',type=Path,default=ROOT/'results/ingredient_validation');a=p.parse_args()
 meals={x.parent.name:x for x in a.predictions_root.glob('*/predictions.json')};sessions={};lock=threading.Lock()
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args): pass
  def send(self,status,data,kind='application/json'):
   raw=json.dumps(data,ensure_ascii=False).encode() if kind=='application/json' else data
   self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(raw)
  def do_GET(self):
   from urllib.parse import urlsplit,parse_qs
   u=urlsplit(self.path)
   if u.path=='/':return self.send(200,HTML.encode(),'text/html; charset=utf-8')
   if u.path=='/meals':return self.send(200,dict(meals=sorted(meals)))
   if u.path=='/image':
    name=parse_qs(u.query).get('meal',[''])[0]
    if name in meals:return self.send(200,(meals[name].parent/'annotated.png').read_bytes(),'image/png')
   self.send(404,dict(error='Not found'))
  def do_POST(self):
   try:
    if self.headers.get('Origin') not in [None,f'http://127.0.0.1:{a.port}',f'http://localhost:{a.port}']:raise ValueError('Origin refused')
    size=int(self.headers.get('Content-Length','0'))
    if not 0<size<32768:raise ValueError('Invalid request size')
    data=json.loads(self.rfile.read(size));name=data['meal']
    if name not in meals:raise ValueError('Unknown meal')
    with lock:
     if self.path=='/open':sessions[name]=dict(review=load_review(meals[name]),revision=sessions.get(name,{}).get('revision',0)+1)
     else:
      if name not in sessions:raise ValueError('Open this meal first')
      state=sessions[name]
      if data.get('revision')!=state['revision']:raise ValueError('Review changed: reopen before continuing')
      if self.path=='/action':
       state['review']=apply_action(state['review'],data['action'],data.get('ingredient_id'),data.get('name'),data.get('note',''));state['revision']+=1
      elif self.path=='/save':return self.send(200,dict(path=str(save_review(state['review'],a.output/name))))
      else:raise ValueError('Unknown endpoint')
     self.send(200,sessions[name])
   except (ValueError,KeyError,TypeError,OSError) as e:self.send(400,dict(error=str(e)))
 server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler)
 print(f'Open http://127.0.0.1:{a.port} | Ctrl+C to stop',flush=True)
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close()
if __name__=='__main__':main()
