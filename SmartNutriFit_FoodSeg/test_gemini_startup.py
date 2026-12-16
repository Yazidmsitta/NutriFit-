"""Startup checks use fake variables and mocked process termination. No Gemini calls."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import start_gemini_chat as startup

ROOT=Path(__file__).resolve().parent
FAKE_ENV={'GEMINI_API_KEY':'SYNTHETIC_STARTUP_KEY_NOT_REAL','GEMINI_MODEL':'gemini-2.5-flash'}


def fake_process(name='analyse_nutrition.py',cwd=ROOT):
    p=Mock()
    p.name.return_value='python.exe'
    p.cwd.return_value=str(cwd)
    p.cmdline.return_value=['python.exe','-B',name,'--port','8768','--photo-workflow']
    p.parent.return_value=None
    return p


def processes(process=None,listeners=True):
    system=Mock()
    system.net_connections.return_value=([SimpleNamespace(status='LISTEN',laddr=SimpleNamespace(port=8768),pid=123)] if listeners else [])
    system.Process.return_value=process or fake_process()
    system.NoSuchProcess=ProcessLookupError
    return system


class StartupTests(unittest.TestCase):
    def test_free_port_does_not_stop_anything(self):
        system=processes(listeners=False)
        startup.prepare_port(ROOT,8768,True,system)
        system.Process.assert_not_called()

    def test_existing_server_without_restart_is_preserved(self):
        p=fake_process();system=processes(p)
        with self.assertRaisesRegex(RuntimeError,'--restart'):
            startup.prepare_port(ROOT,8768,False,system)
        p.terminate.assert_not_called()

    def test_restart_targets_only_project_worker_and_launcher(self):
        worker=fake_process();parent=fake_process();worker.parent.return_value=parent
        startup.prepare_port(ROOT,8768,True,processes(worker))
        worker.terminate.assert_called_once();parent.terminate.assert_called_once()
        worker.wait.assert_called_once_with(timeout=5)

    def test_foreign_app_or_other_project_is_never_stopped(self):
        for p in [fake_process('other.py'),fake_process(cwd=ROOT.parent),fake_process(name='analyse_nutrition.py')]:
            if p is not None and p.cmdline.return_value[2]=='analyse_nutrition.py' and p.cwd.return_value==str(ROOT):
                p.cmdline.return_value=['python.exe','analyse_nutrition.py','--port','8769']
            with self.subTest():
                with self.assertRaises(RuntimeError):startup.prepare_port(ROOT,8768,True,processes(p))
                p.terminate.assert_not_called()

    def test_absent_variables_preserve_existing_app(self):
        with patch.dict(os.environ,{'GEMINI_API_KEY':'','GEMINI_MODEL':''}),patch.object(startup,'prepare_port') as prepare,patch.object(startup.os,'execv') as execute:
            with redirect_stderr(StringIO()):code=startup.main(['--restart'])
            self.assertEqual(code,2);prepare.assert_not_called();execute.assert_not_called()

    def test_launch_uses_same_environment_without_key_in_arguments(self):
        with patch.dict(os.environ,FAKE_ENV),patch.object(startup.Path,'is_file',return_value=True),patch.object(startup,'prepare_port') as prepare,patch.object(startup.os,'execv') as execute:
            out=StringIO()
            with redirect_stdout(out):code=startup.main(['--restart'])
            self.assertEqual(code,0)
            self.assertNotIn(FAKE_ENV['GEMINI_API_KEY'],out.getvalue())
            self.assertNotIn(FAKE_ENV['GEMINI_API_KEY'],str(execute.call_args))
            prepare.assert_called_once_with(ROOT,8768,True)
            self.assertIn('--photo-workflow',execute.call_args.args[1])
            self.assertIn(str(ROOT/'analyse_nutrition.py'),execute.call_args.args[1])
            self.assertEqual(os.environ['GEMINI_API_KEY'],FAKE_ENV['GEMINI_API_KEY'])

    def test_child_python_inherits_fictional_variables(self):
        env=os.environ.copy();env.update(FAKE_ENV);env['PYTHONDONTWRITEBYTECODE']='1'
        code="import os,json;from smartnutrifit.chatbot import GeminiClient;print(json.dumps({'key_present':bool(os.environ.get('GEMINI_API_KEY')),'model_matches':os.environ.get('GEMINI_MODEL')=='gemini-2.5-flash','configured':GeminiClient.configured()}))"
        result=subprocess.run([sys.executable,'-B','-c',code],cwd=ROOT,env=env,capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(result.stdout),{'key_present':True,'model_matches':True,'configured':True})
        self.assertNotIn(FAKE_ENV['GEMINI_API_KEY'],result.stdout+result.stderr)

    def test_chat_panel_always_rechecks_state(self):
        js=(ROOT/'smartnutrifit/static/chatbot.js').read_text(encoding='utf-8')
        self.assertIn("cache: 'no-store'",js)
        self.assertNotIn('if (!loaded)',js)


if __name__=='__main__':unittest.main()
