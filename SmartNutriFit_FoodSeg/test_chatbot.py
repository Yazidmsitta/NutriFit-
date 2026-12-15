"""Chat checks: synthetic nutrition fixtures and fake Gemini only, no real API calls."""
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookiejar import CookieJar
from io import BytesIO
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import tempfile
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPCookieProcessor
from urllib.error import HTTPError

from PIL import Image
from analyse_nutrition import SUGGESTIONS
from smartnutrifit.chat_context import build_context, context_revision
from smartnutrifit.chatbot import ChatError, ChatService, GeminiClient, widget_html
from smartnutrifit import photo_nutrition

ROOT = Path(__file__).resolve().parent


def fixture():
    result = dict(rows=[dict(ingredient_id='portion-66', validated_name='rice', original_name='rice',
                            weight_g=100., weight_source='foodcnn_area_share', food_code='9104',
                            status='calculated', nutrients=dict(kcal=145., protein_g=3., carbs_g=30., fat_g=.5),
                            reference=dict(label='Riz cuit', per_100g=dict(kcal=145., protein_g=3., carbs_g=30., fat_g=.5)))],
                  complete=True, analysis_status='complete', reliability_warnings=[],
                  subtotal=dict(kcal=145., protein_g=3., carbs_g=30., fat_g=.5),
                  meal_totals=dict(kcal=145., protein_g=3., carbs_g=30., fat_g=.5))
    metrics = [dict(class_id=66, preparation='cuit', allocation_g=100., needs_class_review=False, service_context={'status':'served'})]
    return result, metrics, {'grams':100., 'device':'fake-test-device'}


class ContextTests(unittest.TestCase):
    def test_readonly_complete_context(self):
        inputs=fixture(); saved=deepcopy(inputs)
        context=build_context(*inputs, hypotheses={'9104':'riz cuit'}, composition={'source':'test fixture','doi':'test'})
        self.assertEqual(inputs,saved)
        self.assertEqual(context['portions'][0]['grams'],100)
        self.assertEqual(context['portions'][0]['ciqual']['hypothesis'],'riz cuit')
        self.assertEqual(context['meal_totals']['kcal'],145)
        self.assertNotIn('fake-test-device',json.dumps(context))

    def test_missing_values_remain_null(self):
        result,metrics,mass=fixture()
        result.update(complete=False,analysis_status='partial',meal_totals=None)
        result['rows'][0].update(nutrients=None,food_code=None,reference=None,weight_g=None,status='missing_reference')
        metrics[0]['service_context']={'status':'indeterminate'}
        context=build_context(result,metrics,{'error':'private file path must not be sent'})
        self.assertIsNone(context['portions'][0]['nutrients'])
        self.assertIsNone(context['portions'][0]['grams'])
        self.assertIsNone(context['meal_totals'])
        self.assertEqual(context['portions'][0]['service_status'],'indeterminate')
        self.assertNotIn('private file path',json.dumps(context))

    def test_revision_changes_only_with_context(self):
        context=build_context(*fixture())
        self.assertEqual(context_revision(context),context_revision(deepcopy(context)))
        context['portions'][0]['grams']=200
        self.assertNotEqual(context_revision(context),context_revision(build_context(*fixture())))

    def test_references_corrections_and_warnings(self):
        r,m,w=fixture();r['rows'][0].update(validated_name='avocado',original_name='cucumber',weight_source='user_entered')
        r.update(analysis_status='uncertain',reliability_warnings=['classe incertaine'])
        c=build_context(r,m,w,demo_chicken=True)
        self.assertTrue(c['portions'][0]['name_differs_from_original'])
        self.assertEqual(c['portions'][0]['weight_source'],'user_entered')
        self.assertEqual(c['warnings'],['classe incertaine'])
        self.assertTrue(c['demonstration_assumptions']['chicken_only'])


class FakeGemini:
    def __init__(self):self.calls=[]
    def configured(self):return True
    def generate(self,context,history,message):
        self.calls.append(deepcopy((context,history,message)))
        return 'Réponse simulée pour le test, pas un conseil réel.'


def handler(cookie=''):
    return SimpleNamespace(headers={'Cookie':cookie} if cookie else {})


def register(service,h,meal='a'*32,context=None):
    revision=service.register(h,meal,context or build_context(*fixture()))
    if hasattr(h,'_snf_chat_cookie'):
        h.headers['Cookie']=h._snf_chat_cookie.split(';')[0]
    return revision


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.client=FakeGemini();self.service=ChatService(self.client);self.h=handler();self.meal='a'*32
        self.revision=register(self.service,self.h)

    def test_history_and_cookie_security(self):
        self.assertIn('HttpOnly',self.h._snf_chat_cookie)
        self.assertIn('SameSite=Strict',self.h._snf_chat_cookie)
        state=self.service.message(self.h,self.meal,self.revision,'Mon objectif est le maintien.')
        self.assertEqual(len(self.client.calls),1)
        self.assertEqual(state['messages'][-2]['role'],'user')
        self.service.message(self.h,self.meal,self.revision,'Expliquez le repas.')
        self.assertEqual(len(self.client.calls[-1][1]),2)

    def test_session_and_meal_isolation(self):
        self.service.message(self.h,self.meal,self.revision,'Message privé A')
        other=handler();rev=register(self.service,other)
        self.assertNotIn('Message privé A',json.dumps(self.service.snapshot(other,self.meal)))
        second='b'*32;register(self.service,self.h,second)
        self.assertNotIn('Message privé A',json.dumps(self.service.snapshot(self.h,second)))
        with self.assertRaises(ChatError):self.service.snapshot(handler(),self.meal)

    def test_correction_replaces_model_history(self):
        self.service.message(self.h,self.meal,self.revision,'Ancien message sur les 100 g.')
        new=build_context(*fixture());new['portions'][0]['grams']=200
        rev=register(self.service,self.h,context=new)
        self.assertNotEqual(rev,self.revision)
        state=self.service.snapshot(self.h,self.meal)
        self.assertTrue(any(x['obsolete'] for x in state['messages']))
        with self.assertRaises(ChatError) as caught:self.service.message(self.h,self.meal,self.revision,'Question ancienne')
        self.assertEqual(caught.exception.status,409)
        self.service.message(self.h,self.meal,rev,'Nouveau bilan')
        self.assertEqual(self.client.calls[-1][0]['portions'][0]['grams'],200)
        self.assertEqual(self.client.calls[-1][1],[])

    def test_timeout_between_messages_does_not_commit_or_block(self):
        self.service.message(self.h,self.meal,self.revision,'Première question')
        before=self.service.snapshot(self.h,self.meal)
        generate=self.client.generate
        self.client.generate=Mock(side_effect=ChatError('provider_timeout','Délai simulé',504))
        with self.assertRaises(ChatError):self.service.message(self.h,self.meal,self.revision,'Question échouée')
        self.assertEqual(self.service.snapshot(self.h,self.meal),before)
        self.client.generate=generate
        state=self.service.message(self.h,self.meal,self.revision,'Question suivante')
        users=[m['text'] for m in state['messages'] if m['role']=='user']
        self.assertEqual(users,['Première question','Question suivante'])
        self.assertEqual([m['text'] for m in self.client.calls[-1][1] if m['role']=='user'],['Première question'])

    def test_inflight_old_answer_is_discarded(self):
        def delayed(context,history,message):
            new=deepcopy(context);new['portions'][0]['grams']=250
            register(self.service,self.h,context=new)
            return 'Ancienne réponse à ne pas utiliser'
        self.client.generate=delayed
        with self.assertRaises(ChatError) as caught:self.service.message(self.h,self.meal,self.revision,'Question')
        self.assertEqual(caught.exception.code,'stale_context')
        self.assertNotIn('Ancienne réponse',json.dumps(self.service.snapshot(self.h,self.meal)))

    def test_expiry(self):
        now=[0];s=ChatService(self.client,clock=lambda:now[0],ttl=10)
        h=handler();register(s,h);now[0]=11
        with self.assertRaises(ChatError) as caught:s.snapshot(h,self.meal)
        self.assertEqual(caught.exception.code,'session_expired')

    def test_invalid_message_never_calls_provider(self):
        for text in ['', ' '*10, 'x'*2001, None]:
            with self.assertRaises(ChatError):self.service.message(self.h,self.meal,self.revision,text)
        self.assertEqual(self.client.calls,[])


class GeminiClientTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{'GEMINI_API_KEY':'UNIT_TEST_ONLY_SENTINEL','GEMINI_MODEL':'test-model'},clear=True)
        self.env.start();self.addCleanup(self.env.stop)
        self.connection=Mock();self.response=Mock(status_code=200)
        self.response.read.return_value=json.dumps({'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'Réponse de test'}]}}]}).encode()
        self.response.iter_content.side_effect=lambda chunk_size: iter([self.response.read.return_value])
        self.transport=patch('smartnutrifit.chatbot.requests.post',return_value=self.response)
        self.factory=self.transport.start();self.addCleanup(self.transport.stop)

    def test_server_key_header_not_in_prompt(self):
        answer=GeminiClient().generate(build_context(*fixture()),[],'Test')
        self.assertEqual(answer,'Réponse de test')
        call=self.factory.call_args
        self.assertEqual(call.kwargs['headers']['x-goog-api-key'],'UNIT_TEST_ONLY_SENTINEL')
        self.assertNotIn(b'UNIT_TEST_ONLY_SENTINEL',call.kwargs['data'])
        self.assertNotIn('UNIT_TEST_ONLY_SENTINEL',call.args[0])
        self.assertEqual(self.factory.call_args.args[0],'https://generativelanguage.googleapis.com/v1beta/models/test-model:generateContent')
        self.assertTrue(call.kwargs['verify'])
        self.assertFalse(call.kwargs['allow_redirects'])
        self.assertEqual(call.kwargs['timeout'],(10,90))
        self.assertTrue(call.kwargs['stream'])
        payload=json.loads(call.kwargs['data']);self.assertIn('null signifie inconnu',payload['systemInstruction']['parts'][0]['text'])

    def test_three_successive_requests_keep_ordered_history(self):
        history=[]
        for message in ['Objectif maintien','Et mes protéines ?','Et pour demain ?']:
            answer=GeminiClient().generate({},history,message)
            payload=json.loads(self.factory.call_args.kwargs['data'])
            expected=[m['text'] for m in history]+[message]
            actual=[x['parts'][0]['text'] for x in payload['contents'][2:]]
            self.assertEqual(actual,expected)
            self.assertEqual([x['role'] for x in payload['contents'][2:]],['user','model']*(len(history)//2)+['user'])
            history.extend([{'role':'user','text':message},{'role':'assistant','text':answer}])
        self.assertEqual(self.factory.call_count,3)

    def test_configuration_is_read_at_call_time_not_import_time(self):
        self.assertTrue(GeminiClient.configured())
        with patch.dict(os.environ, {'GEMINI_API_KEY': ''}):
            self.assertFalse(GeminiClient.configured())
        self.assertTrue(GeminiClient.configured())
        self.factory.assert_not_called()

    def test_missing_configuration_no_network(self):
        with patch.dict(os.environ,{'GEMINI_API_KEY':''}):
            with self.assertRaises(ChatError) as caught:GeminiClient().generate({},[],'Test')
        self.assertEqual(caught.exception.code,'not_configured');self.factory.assert_not_called()

    def test_bad_model_cannot_change_host_or_path(self):
        with patch.dict(os.environ,{'GEMINI_MODEL':'../malicious?key=value'}):
            self.assertFalse(GeminiClient.configured())
            with self.assertRaises(ChatError):GeminiClient().generate({},[],'Test')
        self.factory.assert_not_called()

    def test_api_errors_are_sanitized(self):
        for status,code in [(403,'provider_access'),(429,'provider_quota'),(500,'provider_unavailable'),(302,'provider_unavailable')]:
            with self.subTest(status=status):
                self.response.status_code=status
                with self.assertRaises(ChatError) as caught:GeminiClient().generate({},[],'Test')
                self.assertEqual(caught.exception.code,code)
                self.assertNotIn('UNIT_TEST_ONLY_SENTINEL',str(caught.exception))
        self.response.read.assert_not_called()

    def test_google_400_invalid_key_is_specific_without_body_leak(self):
        self.response.status_code = 400
        self.response.read.return_value = json.dumps({'error': {
            'status': 'INVALID_ARGUMENT', 'message': 'private details UNIT_TEST_ONLY_SENTINEL',
            'details': [{'reason': 'API_KEY_INVALID', 'metadata': {'secret': 'UNIT_TEST_ONLY_SENTINEL'}}]
        }}).encode()
        with self.assertRaises(ChatError) as caught:
            GeminiClient().generate({}, [], 'Test')
        self.assertEqual(caught.exception.code, 'provider_invalid_key')
        self.assertEqual(caught.exception.status, 502)
        self.assertIn('API_KEY_INVALID', str(caught.exception))
        self.assertNotIn('UNIT_TEST_ONLY_SENTINEL', str(caught.exception))
        self.assertNotIn('private details', str(caught.exception))

    def test_google_400_malformed_or_oversized_error_is_safe(self):
        self.response.status_code = 400
        for body in [b'private server text', b'x' * 16385, b'[]',
                     json.dumps({'error': {'details': 'not a list'}}).encode()]:
            self.response.read.return_value = body
            with self.assertRaises(ChatError) as caught:
                GeminiClient().generate({}, [], 'Test')
            self.assertEqual(caught.exception.code, 'provider_invalid_request')
            self.assertNotIn('private server text', str(caught.exception))

    def test_http_status_messages_distinguish_access_model_and_unavailable(self):
        for status, fragment in [(401, '401'), (403, '403'), (404, '404'), (429, '429'), (503, '503')]:
            self.response.status_code = status
            with self.assertRaises(ChatError) as caught:
                GeminiClient().generate({}, [], 'Test')
            self.assertIn(fragment, str(caught.exception))
            self.assertNotIn('UNIT_TEST_ONLY_SENTINEL', str(caught.exception))

    def test_timeout_does_not_leak_exception(self):
        self.factory.side_effect=__import__('requests').exceptions.Timeout('UNIT_TEST_ONLY_SENTINEL')
        with self.assertRaises(ChatError) as caught:GeminiClient().generate({},[],'Test')
        self.assertNotIn('UNIT_TEST_ONLY_SENTINEL',str(caught.exception))

    def test_blocked_or_invalid_response(self):
        for body in [b'not json',b'{}',json.dumps({'candidates':[{'finishReason':'SAFETY'}]}).encode(),b'x'*65537]:
            self.response.read.return_value=body
            with self.assertRaises(ChatError):GeminiClient().generate({},[],'Test')

    def test_requests_transport_errors_are_distinct_and_safe(self):
        import requests
        cases=[(requests.exceptions.SSLError,'provider_tls'),(requests.exceptions.ProxyError,'provider_proxy'),
               (requests.exceptions.ConnectTimeout,'provider_timeout'),(requests.exceptions.ReadTimeout,'provider_timeout'),
               (requests.exceptions.ConnectionError,'provider_connection')]
        for exception,code in cases:
            with self.subTest(code=code):
                self.factory.side_effect=exception('private UNIT_TEST_ONLY_SENTINEL')
                with self.assertRaises(ChatError) as caught:GeminiClient().generate({},[],'Test')
                self.assertEqual(caught.exception.code,code)
                self.assertNotIn('UNIT_TEST_ONLY_SENTINEL',str(caught.exception));self.assertNotIn('private',str(caught.exception))

    def test_configured_flash_latest_is_not_overridden(self):
        with patch.dict(os.environ,{'GEMINI_MODEL':'gemini-flash-latest'}):
            GeminiClient().generate({},[],'Test')
        self.assertEqual(self.factory.call_args.args[0],'https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent')
        self.response.close.assert_called_once()

    def test_streamed_response_size_is_bounded_and_closed(self):
        self.response.iter_content.side_effect=lambda chunk_size:iter([b'x'*8192]*20)
        with self.assertRaises(ChatError) as caught:GeminiClient().generate({},[],'Test')
        self.assertEqual(caught.exception.code,'provider_response');self.response.close.assert_called_once()

    def test_echoed_secret_is_redacted(self):
        self.response.read.return_value=json.dumps({'candidates':[{'content':{'parts':[{'text':'UNIT_TEST_ONLY_SENTINEL'}]}}]}).encode()
        self.assertNotIn('UNIT_TEST_ONLY_SENTINEL',GeminiClient().generate({},[],'Test'))


class ChatHTTPTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{'GEMINI_API_KEY':'','GEMINI_MODEL':''});self.env.start();self.addCleanup(self.env.stop)
        base=ROOT/'results/chatbot_tests';base.mkdir(parents=True,exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=base);self.addCleanup(self.temp.cleanup)
        self.jobs=Path(self.temp.name);self.meal='a'*32;job=self.jobs/self.meal;prediction=job/'prediction';prediction.mkdir(parents=True)
        Image.new('RGB',(60,40),'white').save(job/'photo.png')
        mask=Image.new('L',(60,40),0)
        from PIL import ImageDraw
        ImageDraw.Draw(mask).rectangle((5,5,40,30),fill=255);mask.save(prediction/'mask_000.png')
        names=json.loads((ROOT/'config/foodseg_trained.json').read_bytes())['names'];self.cid=next(int(k) for k,v in names.items() if v=='rice')
        self.key=f'portion-{self.cid}'
        payload=dict(image={'sha256':hashlib.sha256((job/'photo.png').read_bytes()).hexdigest()},execution={'yolo_device':'synthetic-test-no-model'},
                     visible_ingredients=dict(class_names=names,instances=[dict(id=0,class_id=self.cid,name='rice',score=.95,resolution=960,mask_file='mask_000.png')],
                     portions=[dict(id=self.key,class_id=self.cid,name='rice',region_indices=[0])],postprocessing={'mode':'combined-crossclass'}))
        (prediction/'predictions.json').write_text(json.dumps(payload),encoding='utf-8')
        (job/'meal_mass.json').write_text(json.dumps({'grams':100.,'device':'synthetic-test-no-model'}),encoding='utf-8')
        self.catalog=json.loads((ROOT/'ciqual_nutrition.json').read_bytes())
        self.fake=FakeGemini();self.service=ChatService(self.fake)
        with patch.object(photo_nutrition,'ChatService',return_value=self.service):
            self.route=photo_nutrition.make_photo_workflow(ROOT,self.catalog,SUGGESTIONS,'cpu',jobs=self.jobs)
        route=self.route
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):route(self,self.path)
            def do_POST(self):route(self,self.path)
            def log_message(self,*args):pass
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.thread=Thread(target=self.server.serve_forever);self.thread.start()
        self.addCleanup(self.stop_server)
        self.base=f'http://127.0.0.1:{self.server.server_port}'
        self.opener=build_opener(HTTPCookieProcessor(CookieJar()))

    def stop_server(self):self.server.shutdown();self.thread.join();self.server.server_close()

    def request(self,path,data=None,headers=None,opener=None):
        req=Request(self.base+path,data=data,headers=headers or {})
        try:
            with (opener or self.opener).open(req) as response:return response.status,response.read(),response.headers
        except HTTPError as response:return response.code,response.read(),response.headers

    def open_meal(self):
        status,body,headers=self.request('/photo/'+self.meal)
        self.assertEqual(status,200)
        self.assertIn(b'snf-chat-launch',body)
        _,raw,_=self.request('/photo/'+self.meal+'/chat');return json.loads(raw)

    def send_message(self,revision,text='Explique mon repas.',extra=None,origin=None):
        body={'revision':revision,'message':text};body.update(extra or {})
        headers={'Content-Type':'application/json'}
        if origin:headers['Origin']=origin
        return self.request('/photo/'+self.meal+'/chat',json.dumps(body).encode(),headers)

    def test_requests_response_reaches_chat_endpoint(self):
        self.service.client=GeminiClient()
        response=Mock(status_code=200)
        response.iter_content.return_value=iter([json.dumps({'candidates':[{'content':{'parts':[{'text':'Réponse simulée via requests.'}]},'finishReason':'STOP'}]}).encode()])
        with patch.dict(os.environ,{'GEMINI_API_KEY':'UNIT_TEST_ONLY_SENTINEL','GEMINI_MODEL':'gemini-flash-latest'}), patch('smartnutrifit.chatbot.requests.post',return_value=response) as post:
            state=self.open_meal();status,raw,_=self.send_message(state['revision'])
        self.assertEqual(status,200);body=json.loads(raw)
        self.assertEqual(body['messages'][-1]['text'],'Réponse simulée via requests.')
        self.assertNotIn('UNIT_TEST_ONLY_SENTINEL',raw.decode());post.assert_called_once();response.close.assert_called_once()

    def test_http_success_timeout_then_retry_has_no_duplicate_history(self):
        import requests
        self.service.client=GeminiClient()
        def response(text):
            r=Mock(status_code=200)
            r.iter_content.return_value=iter([json.dumps({'candidates':[{'content':{'parts':[{'text':text}]},'finishReason':'STOP'}]}).encode()])
            return r
        with patch.dict(os.environ,{'GEMINI_API_KEY':'UNIT_TEST_ONLY_SENTINEL','GEMINI_MODEL':'gemini-flash-latest'}), patch('smartnutrifit.chatbot.requests.post') as post:
            state=self.open_meal();post.side_effect=[response('Réponse1'),requests.exceptions.ReadTimeout('UNIT_TEST_ONLY_SENTINEL'),response('Réponse2')]
            self.assertEqual(self.send_message(state['revision'],'Question1')[0],200)
            status,raw,_=self.send_message(state['revision'],'Question2');self.assertEqual(status,504)
            self.assertEqual(json.loads(raw)['error']['code'],'provider_timeout');self.assertNotIn('UNIT_TEST_ONLY_SENTINEL',raw.decode())
            status,raw,_=self.send_message(state['revision'],'Question2');self.assertEqual(status,200)
            users=[m['text'] for m in json.loads(raw)['messages'] if m['role']=='user'];self.assertEqual(users,['Question1','Question2'])
            failed=json.loads(post.call_args_list[1].kwargs['data']);retry=json.loads(post.call_args_list[2].kwargs['data'])
            self.assertEqual(failed['contents'],retry['contents']);self.assertEqual(post.call_count,3)
            self.assertEqual(post.call_args.kwargs['timeout'],(10,90))

    def test_widget_assets_and_conversation(self):
        state=self.open_meal()
        for name,mime in [('chatbot.js','javascript'),('chatbot.css','css')]:
            status,body,headers=self.request('/photo/chat-assets/'+name)
            self.assertEqual(status,200);self.assertIn(mime,headers['Content-Type'])
        status,raw,_=self.send_message(state['revision'])
        self.assertEqual(status,200)
        self.assertEqual(len(self.fake.calls),1)
        context=self.fake.calls[0][0]
        self.assertEqual(context['portions'][0]['ciqual']['code'],'9104')
        self.assertEqual(context['portions'][0]['grams'],100)
        self.assertNotIn(str(ROOT),json.dumps(context))
        self.assertIn('textContent',(ROOT/'smartnutrifit/static/chatbot.js').read_text())
        self.assertNotIn('innerHTML',(ROOT/'smartnutrifit/static/chatbot.js').read_text())

    def test_recalculation_and_save_feed_new_values(self):
        initial=self.open_meal();self.send_message(initial['revision'])
        form={'action':'save','grams-'+self.key:'200','food-'+self.key:'9104'}
        status,body,_=self.request('/photo/'+self.meal,urlencode(form).encode(),{'Content-Type':'application/x-www-form-urlencoded'})
        self.assertEqual(status,200);self.assertIn('Résultat enregistré avec succès'.encode(),body)
        _,raw,_=self.request('/photo/'+self.meal+'/chat');updated=json.loads(raw)
        self.assertNotEqual(initial['revision'],updated['revision'])
        self.assertEqual(self.send_message(initial['revision'])[0],409)
        self.assertEqual(self.send_message(updated['revision'])[0],200)
        self.assertEqual(self.fake.calls[-1][0]['portions'][0]['grams'],200)
        self.assertEqual(self.fake.calls[-1][0]['portions'][0]['weight_source'],'user_entered')
        self.assertEqual(self.fake.calls[-1][1],[])
        saved=json.loads(next((self.jobs/self.meal).glob('nutrition_*.json')).read_bytes())
        self.assertEqual(saved['rows'][0]['nutrients']['kcal'],self.fake.calls[-1][0]['portions'][0]['nutrients']['kcal'])
        self.assertNotIn('messages',saved)

    def test_reclassification_updates_name_and_reference(self):
        initial=self.open_meal()
        avocado=next(int(k) for k,v in json.loads((ROOT/'config/foodseg_trained.json').read_bytes())['names'].items() if v=='avocado')
        data=urlencode({'action':'calculate','class-'+self.key:str(avocado),'grams-'+self.key:'100'}).encode()
        self.assertEqual(self.request('/photo/'+self.meal,data,{'Content-Type':'application/x-www-form-urlencoded'})[0],200)
        _,raw,_=self.request('/photo/'+self.meal+'/chat');state=json.loads(raw)
        self.send_message(state['revision'])
        row=self.fake.calls[-1][0]['portions'][0]
        self.assertEqual(row['class_name'],'avocado');self.assertEqual(row['ciqual']['code'],'13004')
        self.assertTrue(row['name_differs_from_original'])

    def test_missing_key_does_not_break_meal_or_leak_key(self):
        self.service.client=GeminiClient();state=self.open_meal()
        self.assertFalse(state['configured'])
        with patch('smartnutrifit.chatbot.requests.post') as connection:
            status,body,_=self.send_message(state['revision']);self.assertEqual(status,503)
            connection.assert_not_called()
        self.assertEqual(self.request('/photo/'+self.meal)[0],200)

    def test_invalid_key_cause_reaches_chat_http_response_without_secret(self):
        state = self.open_meal()
        self.fake.generate = Mock(side_effect=ChatError('provider_invalid_key',
            'Google refuse la clé API (HTTP 400, API_KEY_INVALID).', 502))
        status, raw, headers = self.send_message(state['revision'])
        self.assertEqual(status, 502)
        payload = json.loads(raw)
        self.assertEqual(payload['error']['code'], 'provider_invalid_key')
        self.assertIn('API_KEY_INVALID', payload['error']['message'])
        self.assertEqual(self.request('/photo/' + self.meal)[0], 200)

    def test_origin_context_tamper_and_other_browser_denied(self):
        state=self.open_meal()
        self.assertEqual(self.send_message(state['revision'],origin='https://evil.invalid')[0],403)
        self.assertEqual(self.send_message(state['revision'],extra={'context':{'kcal':999}})[0],400)
        self.assertEqual(self.request('/photo/'+self.meal+'/chat',opener=build_opener())[0],403)
        self.assertEqual(self.fake.calls,[])

    def test_home_has_no_chat_and_assets_allowlist(self):
        status,body,_=self.request('/photo');self.assertEqual(status,200);self.assertNotIn(b'snf-chat-launch',body)
        self.assertEqual(self.request('/photo/chat-assets/not-a-file.js')[0],404)

    def test_chat_context_failure_preserves_nutrition_page(self):
        with patch.object(photo_nutrition, 'build_context', side_effect=ValueError('private failure detail')):
            status, body, _ = self.request('/photo/' + self.meal)
        self.assertEqual(status, 200)
        self.assertIn('Bilan nutritionnel'.encode(), body)
        self.assertNotIn(b'private failure detail', body)
        self.assertIn('Conseiller IA momentanément indisponible'.encode(), body)

    def test_existing_result_markup_and_calculation_unchanged(self):
        # Compare the current page with/without its optional widget; old pre-chat backups
        # predate the independently implemented permanent-correction controls.
        def render(route):
            h=SimpleNamespace(headers={},command='GET',server=SimpleNamespace(server_port=self.server.server_port),wfile=BytesIO())
            h.send_response=lambda *a:None;h.send_header=lambda *a:None;h.end_headers=lambda:None
            route(h,'/photo/'+self.meal)
            return h.wfile.getvalue().decode(),h
        with patch.object(photo_nutrition, 'widget_html', return_value=''):
            before,_=render(self.route)
        after,h=render(self.route)
        h.headers['Cookie']=h._snf_chat_cookie.split(';')[0]
        revision=self.service.snapshot(h,self.meal)['revision']
        self.assertEqual(after.replace(widget_html(self.meal,revision),''),before)


if __name__=='__main__':unittest.main()
