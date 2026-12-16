"""Synthetic-only tests; no listening server, model inference or external API."""
import hashlib,json,tempfile,unittest
from pathlib import Path
from io import BytesIO
from types import SimpleNamespace
from urllib.parse import urlencode
from unittest.mock import patch
import cv2,numpy as np
from PIL import Image
from smartnutrifit.detection_corrections import CorrectionStore,resolve,sha_bytes,candidates
import smartnutrifit.photo_nutrition as photo
ROOT=Path(__file__).resolve().parent

class StoreTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.store=CorrectionStore(Path(self.temp.name)/'store')
  self.key=sha_bytes(b'SYNTHETIC IMAGE A');self.other=sha_bytes(b'SYNTHETIC IMAGE B')
  self.selector=dict(class_id=57,name='soup',mask_sha256='f'*64,shape=[30,30])
 def test_images_separate_and_restore_keeps_history(self):
  a=self.store.save(self.key,[self.selector],'');self.assertEqual(self.store.load(self.other)['ignored'],[])
  self.store.save(self.key,[],a['revision']);self.assertEqual(self.store.load(self.key)['ignored'],[])
  self.assertEqual(len(list((self.store.directory/'history'/self.key).glob('*.json'))),1)
 def test_stale_revision_refused(self):
  self.store.save(self.key,[self.selector],'')
  with self.assertRaises(ValueError):self.store.save(self.key,[],'')
 def test_match_by_class_and_mask_not_index(self):
  available=[dict(self.selector,index=88)]
  self.assertEqual(resolve([self.selector],available),({88},[]))
  self.assertEqual(resolve([self.selector],[dict(self.selector,index=0,class_id=58)])[0],set())
 def test_changed_or_ambiguous_masks_not_blindly_excluded(self):
  self.assertEqual(resolve([self.selector],[dict(self.selector,index=1,mask_sha256='0'*64)])[0],set())
  self.assertEqual(resolve([self.selector],[dict(self.selector,index=1),dict(self.selector,index=2)])[0],set())
 def test_bad_hash_and_corrupt_file_refused(self):
  with self.assertRaises(ValueError):self.store.load('../other')
  self.store.directory.mkdir();(self.store.directory/(self.key+'.json')).write_text('invalid')
  with self.assertRaises(ValueError):self.store.load(self.key)
 def test_content_identity_does_not_depend_on_name(self):
  self.assertEqual(sha_bytes(b'SAME IMAGE'),sha_bytes(b'SAME IMAGE'))
  self.assertNotEqual(sha_bytes(b'SAME IMAGE'),sha_bytes(b'DIFFERENT IMAGE'))

class Handler:
 def __init__(self,raw=None):
  self.command='GET' if raw is None else 'POST';self.headers={} if raw is None else {'Content-Length':str(len(raw))}
  self.rfile=BytesIO(raw or b'');self.wfile=BytesIO();self.server=SimpleNamespace(server_port=8768);self.status=None;self.response_headers={}
 def send_response(self,status):self.status=status
 def send_header(self,k,v):self.response_headers[k]=v
 def end_headers(self):pass
 def send_error(self,status):self.status=status

class FakeRecognition:
 def __init__(self,**kwargs):pass
 def predict(self,path,output,**kwargs):
  output=Path(output);output.mkdir();regions=[];portions=[]
  for i,(cid,name,ys,xs) in enumerate([(30,'strawberry',slice(2,8),slice(2,8)),(58,'bread',slice(2,8),slice(14,20)),(57,'soup',slice(20,27),slice(20,27))]):
   mask=np.zeros((30,30),dtype=np.uint8);mask[ys,xs]=255
   maskfile=f'mask_{i}.png';(output/maskfile).write_bytes(cv2.imencode('.png',mask)[1].tobytes())
   regions.append(dict(id=i,class_id=cid,name=name,score=.99,resolution=960,mask_file=maskfile))
   portions.append(dict(id=f'portion-{cid}',class_id=cid,name=name,region_indices=[i]))
  payload=dict(image=dict(sha256=sha_bytes(Path(path).read_bytes())),execution=dict(yolo_device='SYNTHETIC NO GPU'),visible_ingredients=dict(class_names={'30':'strawberry','58':'bread','57':'soup'},instances=regions,portions=portions,postprocessing={'mode':'combined-crossclass'}))
  (output/'predictions.json').write_text(json.dumps(payload),encoding='utf-8')

class FlowTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  (self.root/'portion_calibration.json').write_text(json.dumps({'samples':[],'approved_profiles':[]}))
  fake_chat=SimpleNamespace(handle=lambda *x:False,register=lambda *x:{})
  for target,value in [('ChatService',lambda:fake_chat),('widget_html',lambda *a:''),('build_context',lambda *a,**k:{}),('detect_scale',unittest.mock.Mock(side_effect=ValueError('NO MARKER IN SYNTHETIC TEST'))),('service_context',lambda im,masks:{k:{'status':'served'} for k in masks}),('FoodMass',lambda *a:SimpleNamespace(predict=lambda image:{'grams':300.,'device':'SYNTHETIC NO MODEL'}))]:
   patcher=patch.object(photo,target,value);patcher.start();self.addCleanup(patcher.stop)
  patcher=patch.dict('sys.modules',{'smartnutrifit.recognition':SimpleNamespace(RecognitionPipeline=FakeRecognition)});patcher.start();self.addCleanup(patcher.stop)
  self.catalog=json.loads((ROOT/'ciqual_nutrition.json').read_bytes())
  self.route=photo.make_photo_workflow(self.root,self.catalog,{'strawberry':'13014','bread':'7110'},'cpu')
  buffer=BytesIO();Image.new('RGB',(30,30),(245,245,245)).save(buffer,format='PNG');self.raw=buffer.getvalue()
 def request(self,path,form=None,raw=None):
  if form is not None:raw=urlencode(form).encode()
  h=Handler(raw);self.route(h,path)
  self.assertEqual(h.status,200,h.wfile.getvalue()[:250]);return h.wfile.getvalue()
 def upload(self,raw=None):return self.request('/photo',raw=self.raw if raw is None else raw).decode()
 def save_soup(self,path):
  return self.request(path,form={'action':'save_corrections','detection_controls':'yes','class-portion-57':'','class-portion-30':'30','class-portion-58':'58','manual_count':'1','corrections_revision':''})
 def test_ignore_is_persistent_and_raw_predictions_unchanged(self):
  path=self.upload();job=self.root/'results/nutrition/photo'/path.split('/')[-1];pred=job/'prediction/predictions.json';before=pred.read_bytes()
  original=self.request(path+'/preview');response=self.save_soup(path).decode();self.assertIn('Corrections enregistrées avec succès',response)
  cards=response.split('<section aria-label="Résultats nutritionnels">')[1].split('</section>')[0]
  self.assertNotIn('<h3>soup</h3>',cards);self.assertIn('Fraises',cards);self.assertIn('Pain',cards)
  corrected=self.request(path+'/preview');old=cv2.imdecode(np.frombuffer(original,np.uint8),cv2.IMREAD_COLOR);new=cv2.imdecode(np.frombuffer(corrected,np.uint8),cv2.IMREAD_COLOR)
  self.assertFalse(np.array_equal(old[22,20],new[22,20]));self.assertTrue(np.array_equal(new[22,20],[245,245,245]))
  self.assertEqual(pred.read_bytes(),before)
  second=self.upload();page=self.request(second).decode();self.assertIn('Corrections enregistrées appliquées',page)
  self.request(second,form={'action':'save','manual_count':'1'})
  job2=self.root/'results/nutrition/photo'/second.split('/')[-1];saved=json.loads(next(job2.glob('nutrition_*.json')).read_text(encoding='utf-8'))
  self.assertEqual(len(saved['rows']),2);self.assertEqual(saved['allocated_total_g'],300.)
  self.assertEqual(saved['manual_detection_corrections']['ignored_indices'],[2]);self.assertEqual(saved['foodcnn']['grams'],300.)
 def test_unsaved_exclusion_stays_local_to_current_analysis(self):
  path=self.upload();self.request(path,form={'action':'calculate','class-portion-57':''})
  page=self.request(path).decode();cards=page.split('<section aria-label="Résultats nutritionnels">')[1].split('</section>')[0]
  self.assertNotIn('<h3>soup</h3>',cards)
  fresh=self.request(self.upload()).decode();self.assertIn('<h3>soup</h3>',fresh)
 def test_ignored_piece_does_not_remove_other_piece_of_same_class(self):
  path=self.upload();job=self.root/'results/nutrition/photo'/path.split('/')[-1];pred=job/'prediction/predictions.json';payload=json.loads(pred.read_text())
  row=dict(payload['visible_ingredients']['instances'][2]);row.update(id=3,class_id=30,name='strawberry',mask_file='mask_extra.png')
  mask=np.zeros((30,30),dtype=np.uint8);mask[15:18,2:5]=255;(job/'prediction/mask_extra.png').write_bytes(cv2.imencode('.png',mask)[1].tobytes())
  payload['visible_ingredients']['instances'].append(row);payload['visible_ingredients']['portions'][0]['region_indices'].append(3)
  pred.write_text(json.dumps(payload),encoding='utf-8')
  page=self.request(path,form={'action':'save_corrections','detection_controls':'yes','ignore-detection-3':'yes','corrections_revision':''}).decode()
  cards=page.split('<section aria-label="Résultats nutritionnels">')[1].split('</section>')[0];self.assertIn('<h3>Fraises</h3>',cards)
  store=CorrectionStore(self.root/'results/manual_detection_corrections');entry=store.load(sha_bytes(self.raw));self.assertEqual(len(entry['ignored']),1)
  available=candidates(job/'prediction',payload['visible_ingredients']);self.assertEqual(resolve(entry['ignored'],available)[0],{3})
 def test_save_button_outside_collapsed_details_and_inside_form(self):
  from html.parser import HTMLParser
  path=self.upload();page=self.request(path).decode()
  class Parser(HTMLParser):
   def __init__(self):super().__init__();self.details=0;self.forms=[];self.buttons=[]
   def handle_starttag(self,tag,attrs):
    a=dict(attrs)
    if tag=='details':self.details+=1
    if tag=='form':self.forms.append(a.get('id'))
    if tag=='button' and a.get('value')=='save_corrections':self.buttons.append((self.details,self.forms[:],a))
   def handle_endtag(self,tag):
    if tag=='details':self.details-=1
    if tag=='form':self.forms.pop()
  parsed=Parser();parsed.feed(page);self.assertEqual(len(parsed.buttons),1)
  depth,forms,attrs=parsed.buttons[0];self.assertEqual(depth,0);self.assertIn('corrections',forms)
  self.assertEqual(attrs.get('type'),'submit');self.assertNotIn('disabled',attrs)
  h=Handler();self.route(h,path);self.assertEqual(h.response_headers['X-SmartNutriFit-Photo-UI'],'persistent-corrections-v2')
 def test_old_job_has_visible_explanation_not_silent_missing_button(self):
  path=self.upload();job=self.root/'results/nutrition/photo'/path.split('/')[-1]
  (job/'source_image.json').rename(job/'source_image_saved_for_test.json')
  page=self.request(path).decode();self.assertIn('Enregistrer les corrections',page)
  self.assertIn('cette ancienne analyse ne possède pas son empreinte',page)
 def test_persistence_survives_workflow_recreation(self):
  path=self.upload();self.save_soup(path)
  self.route=photo.make_photo_workflow(self.root,self.catalog,{'strawberry':'13014','bread':'7110'},'cpu')
  page=self.request(self.upload()).decode();self.assertIn('Corrections enregistrées appliquées',page)
  cards=page.split('<section aria-label="Résultats nutritionnels">')[1].split('</section>')[0];self.assertNotIn('<h3>soup</h3>',cards)
 def test_other_photo_not_affected(self):
  self.save_soup(self.upload());buffer=BytesIO();Image.new('RGB',(30,30),(240,240,240)).save(buffer,format='PNG');other=self.upload(buffer.getvalue())
  page=self.request(other).decode();self.assertNotIn('Corrections enregistrées appliquées',page)
  self.assertIn('<h3>soup</h3>',page)
 def test_cancel_restores_soup_and_next_import(self):
  path=self.upload();self.save_soup(path);store=CorrectionStore(self.root/'results/manual_detection_corrections');rev=store.load(sha_bytes(self.raw))['revision']
  page=self.request(path,form={'action':'reset_corrections','corrections_revision':rev}).decode();self.assertIn('Prédictions YOLO rétablies',page);self.assertIn('<h3>soup</h3>',page)
  self.assertIn('<h3>soup</h3>',self.request(self.upload()).decode())
 def test_modify_saved_exclusion(self):
  path=self.upload();self.save_soup(path);rev=CorrectionStore(self.root/'results/manual_detection_corrections').load(sha_bytes(self.raw))['revision']
  page=self.request(path,form={'action':'save_corrections','detection_controls':'yes','ignore-detection-1':'yes','corrections_revision':rev}).decode()
  cards=page.split('<section aria-label="Résultats nutritionnels">')[1].split('</section>')[0];self.assertNotIn('<h3>Pain</h3>',cards);self.assertIn('<h3>soup</h3>',cards)
 def test_no_photo_mutation_can_reuse_identity(self):
  path=self.upload();job=self.root/'results/nutrition/photo'/path.split('/')[-1];(job/'photo.png').write_bytes(b'CHANGED SYNTHETIC FILE')
  h=Handler();self.route(h,path);self.assertEqual(h.status,400)

if __name__=='__main__':unittest.main()
