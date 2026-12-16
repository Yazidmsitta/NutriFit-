"""Persistence tests: real disk, fresh instances, geometry and replay of saved real YOLO outputs.
No model training, production server or Gemini request. Real-case replay is explicitly identified.
"""
import json,shutil,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import patch
import cv2,numpy as np
from smartnutrifit.detection_corrections import CorrectionStore,mask_descriptor,resolve,resolve_detailed,sha_bytes
from test_detection_corrections import Handler
import smartnutrifit.photo_nutrition as photo
ROOT=Path(__file__).resolve().parent

class GeometryPersistenceTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)/'store'
  self.a=np.zeros((200,240),np.uint8);self.a[40:130,50:160]=1
  self.b=np.roll(self.a,1,axis=1);self.far=np.zeros_like(self.a);self.far[140:195,170:230]=1
  self.key=sha_bytes(b'SYNTHETIC PHOTO A')
 def row(self,mask,index=0,cid=57):return dict(index=index,class_id=cid,name='synthetic',**mask_descriptor(mask))
 def test_disk_reload_small_variation_and_reordered_indices(self):
  store=CorrectionStore(self.path);s=self.row(self.a);s.pop('index');store.save(self.key,[s],'')
  del store
  loaded=CorrectionStore(self.path).load(self.key)
  available=[self.row(self.far,index=8),self.row(self.b,index=42)]
  ignored,unmatched,evidence=resolve_detailed(loaded['ignored'],available)
  self.assertEqual(ignored,{42});self.assertFalse(unmatched);self.assertEqual(evidence[0]['method'],'spatial_mask_and_box')
 def test_same_class_separate_piece_preserved(self):
  s=self.row(self.a);self.assertEqual(resolve([s],[self.row(self.far,0),self.row(self.b,1)])[0],{1})
 def test_multiple_spatial_candidates_are_not_chosen_by_score(self):
  shifted=np.roll(self.a,-1,axis=1);s=self.row(self.a)
  ignored,unmatched=resolve([s],[self.row(self.b,0),self.row(shifted,1)])
  self.assertFalse(ignored);self.assertEqual(len(unmatched),1)
 def test_contained_piece_or_changed_class_not_matched(self):
  small=np.zeros_like(self.a);small[60:80,70:90]=1;s=self.row(self.a)
  self.assertFalse(resolve([s],[self.row(small,0)])[0]);self.assertFalse(resolve([s],[self.row(self.b,0,cid=58)])[0])
 def test_multiple_exclusions_and_cancel_persist(self):
  a=self.row(self.a);b=self.row(self.far)
  for row in [a,b]:row.pop('index')
  store=CorrectionStore(self.path);entry=store.save(self.key,[a,b],'');loaded=CorrectionStore(self.path).load(self.key)
  self.assertEqual(resolve(loaded['ignored'],[self.row(self.far,4),self.row(self.b,9)])[0],{4,9})
  self.assertEqual(CorrectionStore(self.path).load(sha_bytes(b'SYNTHETIC PHOTO B'))['ignored'],[])
  store.save(self.key,[],entry['revision']);self.assertEqual(CorrectionStore(self.path).load(self.key)['ignored'],[])
  self.assertTrue(list((self.path/'history'/self.key).glob('*.json')))
 def test_two_saved_regions_cannot_silently_claim_one_detection(self):
  a=self.row(np.roll(self.a,-1,axis=1));b=self.row(np.roll(self.a,1,axis=1))
  ignored,unmatched=resolve([a,b],[self.row(self.a,0)]);self.assertFalse(ignored);self.assertEqual(len(unmatched),2)

class RealSavedMealReplayTests(unittest.TestCase):
 def test_actual_foodseg73_reimport_after_new_application_state(self):
  raw_file=ROOT/'training_foodseg/foodseg103_yolo_v2/images/val/foodseg_73.png'
  snapshots=[ROOT/'results/nutrition/photo'/x for x in ['74cddbb3098345729b2d59479fece13e','e19b7b82e0bb4d3dbd6e4f38e814ab13']]
  for p in [raw_file,*[x/'prediction/predictions.json' for x in snapshots]]:
   if not p.is_file():self.skipTest('Optional real replay resources are local-only; synthetic persistence tests remain active')
  out=ROOT/'results'/('persistence_restart_check_20261214_'+uuid4().hex[:8]);out.mkdir();contexts=[];which=[0]
  (out/'portion_calibration.json').write_text(json.dumps({'samples':[],'approved_profiles':[]}))
  catalog=json.loads((ROOT/'ciqual_nutrition.json').read_bytes());suggestions={'strawberry':'13014','bread':'7110'}
  class ReplayRecognition:
   def __init__(self,**kwargs):pass
   def predict(self,source,destination,**kwargs):shutil.copytree(snapshots[which[0]]/'prediction',destination)
  class ReplayMass:
   def __init__(self,*args):pass
   def predict(self,image):return json.loads((snapshots[which[0]]/'meal_mass.json').read_bytes())
  class CaptureChat:
   def handle(self,*args):return False
   def register(self,handler,meal,context):contexts.append(context);return 'replay-test'
  def call(route,path,raw=None,form=None):
   from urllib.parse import urlencode
   h=Handler(urlencode(form).encode() if form is not None else raw);route(h,path)
   self.assertEqual(h.status,200,h.wfile.getvalue()[:300]);return h.wfile.getvalue()
  with patch.dict('sys.modules',{'smartnutrifit.recognition':SimpleNamespace(RecognitionPipeline=ReplayRecognition)}),patch.object(photo,'FoodMass',ReplayMass),patch.object(photo,'ChatService',CaptureChat),patch.object(photo,'widget_html',return_value=''):
   first=photo.make_photo_workflow(out,catalog,suggestions,'cpu')
   path=call(first,'/photo',raw=raw_file.read_bytes()).decode();job=out/'results/nutrition/photo'/path.rsplit('/',1)[1]
   before=call(first,path+'/preview');(out/'preview_before.png').write_bytes(before)
   call(first,path,form={'action':'save_corrections','detection_controls':'yes','ignore-detection-2':'yes','corrections_revision':''})
   key=sha_bytes(raw_file.read_bytes());saved_file=out/'results/manual_detection_corrections'/(key+'.json');self.assertTrue(saved_file.is_file())
   saved=json.loads(saved_file.read_text());self.assertIn('mask_data',saved['ignored'][0])
   # Also reload and match in a completely separate Python process.
   import subprocess,sys
   code='''import json,sys; from pathlib import Path; from smartnutrifit.detection_corrections import CorrectionStore,candidates,resolve; store=CorrectionStore(Path(sys.argv[1])); p=Path(sys.argv[3]); payload=json.loads((p/'predictions.json').read_bytes()); print(json.dumps(sorted(resolve(store.load(sys.argv[2])['ignored'],candidates(p,payload['visible_ingredients']))[0])))'''
   check=subprocess.run([sys.executable,'-B','-c',code,str(out/'results/manual_detection_corrections'),key,str(snapshots[1]/'prediction')],cwd=ROOT,capture_output=True,text=True,timeout=30,check=True)
   self.assertEqual(json.loads(check.stdout),[2])
   del first
   which[0]=1
   second=photo.make_photo_workflow(out,catalog,suggestions,'cpu')
   # New route instance, new pipeline instance, new job, exact same uploaded bytes.
   new_path=call(second,'/photo',raw=raw_file.read_bytes()).decode();new_job=out/'results/nutrition/photo'/new_path.rsplit('/',1)[1]
   page=call(second,new_path).decode();(out/'result_after_restart.html').write_text(page,encoding='utf-8')
   self.assertIn('Corrections enregistrées appliquées',page)
   self.assertNotIn('Certaines corrections ne correspondent plus',page)
   cards=page.split('<section aria-label="Résultats nutritionnels">')[1].split('</section>')[0]
   self.assertNotIn('<h3>soup</h3>',cards);self.assertIn('Fraises',cards);self.assertIn('Pain',cards)
   after=call(second,new_path+'/preview');(out/'preview_after.png').write_bytes(after)
   self.assertNotEqual(before,after)
   # Same second snapshot without manual exclusions for a fair visual comparison.
   third_root=out/'uncorrected_same_snapshot';third_root.mkdir();(third_root/'portion_calibration.json').write_text(json.dumps({'samples':[],'approved_profiles':[]}))
   third=photo.make_photo_workflow(third_root,catalog,suggestions,'cpu')
   uncorrected_path=call(third,'/photo',raw=raw_file.read_bytes()).decode();uncorrected=call(third,uncorrected_path+'/preview')
   self.assertNotEqual(after,uncorrected);(out/'preview_uncorrected_same_snapshot.png').write_bytes(uncorrected)
   call(second,new_path,form={'action':'save','manual_count':'1'})
   nutrition=json.loads(next(new_job.glob('nutrition_*.json')).read_text(encoding='utf-8'))
   self.assertEqual({x['validated_name'] for x in nutrition['rows']},{'bread','strawberry'})
   self.assertEqual(nutrition['allocated_total_g'],nutrition['foodcnn']['grams'])
   self.assertEqual(nutrition['manual_detection_corrections']['ignored_indices'],[2])
   matching=nutrition['manual_detection_corrections']['matching'];self.assertEqual(matching[0]['method'],'spatial_mask_and_box')
   raw_after=(new_job/'prediction/predictions.json').read_bytes();self.assertEqual(raw_after,(snapshots[1]/'prediction/predictions.json').read_bytes())
   self.assertEqual(len(json.loads(raw_after)['visible_ingredients']['instances']),3)
   # Last second-workflow context corresponds to the saved corrected result.
   self.assertEqual({p['class_name'] for p in contexts[-1]['portions']},{'bread','strawberry'})
   report=dict(passed=True,mode='Replay of actual saved YOLO/FoodCNN outputs through real application routes; no fresh inference or Gemini API',
     resources=[str(x.relative_to(ROOT)) for x in snapshots],photo_sha256=key,application_recreated=True,separate_python_process_reloaded=True,disk_reloaded=True,matching=matching,
     retained_foods=[x['validated_name'] for x in nutrition['rows']],foodcnn_g=nutrition['foodcnn']['grams'],allocated_g=nutrition['allocated_total_g'],
     nutrition_subtotal=nutrition['subtotal'],nutrition_complete=nutrition['complete'],raw_predictions_unchanged=True,chat_context_consistent=True)
   (out/'verification.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8');print('\nREAL REPLAY EVIDENCE:',out)

if __name__=='__main__':unittest.main()
