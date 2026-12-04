import importlib.util,unittest,tempfile,os
from pathlib import Path
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('launcher',Path(__file__).parents[1]/'linux/wine-readonly-api.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tests(unittest.TestCase):
 def run_watch(self,checks,polls=None):
  now=[0];calls=iter(checks);polls=iter(polls or [None]*30)
  class Child:
   returncode=0
   def poll(self):return next(polls,0)
  return m.watch(Child(),lambda:next(calls,False),clock=lambda:now[0],sleep=lambda n:now.__setitem__(0,now[0]+n),startup_seconds=3,interval=1,max_failures=3)
 def test_missing_startup_socket_eventually_fails(self):
  with self.assertRaisesRegex(RuntimeError,'STARTUP_TIMEOUT'):self.run_watch([False]*9)
 def test_lost_socket_restarts_even_when_process_alive(self):
  with self.assertRaisesRegex(RuntimeError,'LIVENESS_LOST'):self.run_watch([True,False,False,False])
 def test_transient_failures_do_not_restart(self):self.assertEqual(self.run_watch([True,False,False,True],polls=[None]*4+[0]),70)
 def test_delayed_startup_is_allowed(self):self.assertEqual(self.run_watch([False,False,True,True],polls=[None]*4+[0]),70)
 def test_clean_unexpected_exit_still_triggers_systemd_restart(self):self.assertEqual(self.run_watch([],polls=[0]),70)
 def test_cleanup_scope_excludes_execution_and_other_account(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   for pid,home,prefix,entry in [(101,'/account/a','/account/a/wine','demo_readonly_api'),(102,'/account/b','/account/b/wine','demo_readonly_api'),(103,'/account/a','/account/a/wine','demo_worker')]:
    p=root/str(pid);p.mkdir();(p/'cmdline').write_bytes(('python.exe\0-c\0'+entry).encode());(p/'environ').write_bytes(('HOME='+home+'\0WINEPREFIX='+prefix).encode())
   self.assertEqual(m.api_processes(Path('/account/a'),Path('/account/a/wine'),proc=root),[101])
 def test_cleanup_never_terminates_terminal_or_wineserver(self):
  with patch.object(m,'api_processes',return_value=[101]),patch.object(m.os,'kill') as kill,patch.object(m.time,'sleep'):
   m.clear_owned_apis(Path('/account/a'),Path('/account/a/wine'))
  self.assertEqual([call.args[0] for call in kill.call_args_list],[101,101])
 def test_liveness_route_is_authenticated_and_never_calls_sdk(self):
  import sys;sys.path.insert(0,str(Path(__file__).parents[2]/'vps-mt5-service'))
  from demo_readonly_api import create_app
  from fastapi.testclient import TestClient
  with patch('demo_readonly_api.probe',side_effect=AssertionError('No SDK calls allowed')):
   client=TestClient(create_app(object(),{'account_mode':'demo'},'fixture-only','x'*64));self.assertEqual(client.get('/livez').status_code,401)
   r=client.get('/livez',headers={'Authorization':'Bearer '+'x'*64});self.assertEqual(r.status_code,200);self.assertFalse(r.json()['execution_enabled'])
if __name__=='__main__':unittest.main()
