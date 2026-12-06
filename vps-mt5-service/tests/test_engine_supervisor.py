import importlib.util,json,os,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from demo_worker import DemoAccount
from session_authority import make_grant
spec=importlib.util.spec_from_file_location('engine_supervisor',Path(__file__).resolve().parents[2]/'infra/linux/engine-supervisor.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
class SupervisorTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.home=Path(self.tmp.name)/'home';self.root=Path(self.tmp.name)/'private';self.root.mkdir();self.home.mkdir()
  for name in ['python/python.exe','terminal/terminal64.exe']:
   p=self.home/name;p.parent.mkdir(exist_ok=True);p.touch()
  wine=lambda p:'Z:'+str(p).replace('/','\\')
  self.cfg=DemoAccount(broker='deriv',login=1,server='Fixture',terminal_path=wine(self.home/'terminal/terminal64.exe'),journal_path=wine(self.home/'state.db'),expected_sdk_version='5.0.6231')
  self.write('account.json',self.cfg.model_dump_json());self.write('gateway-id','a'*32);self.write('api-token','b'*64);self.write('broker-password','private-test-only');self.write('mt5-session-verifier-key',(b'k'*32).hex());self.write('mt5-session-authorization',make_grant(self.cfg,'a'*32,b'k'*32,'connect-read',60).decode())
 def write(self,name,value):
  p=self.root/name;p.write_text(value);p.chmod(0o600)
 def test_packet_checks_private_files_without_loading_vendor_sdk(self):
  self.assertEqual(module.packet(self.root,self.home,8301)['credentials']['api-token'],'b'*64)
  self.assertNotIn('MetaTrader5',sys.modules)
 def test_credentials_symlink_and_public_permission_refused(self):
  p=self.root/'api-token';p.chmod(0o644)
  with self.assertRaises(ValueError):module.packet(self.root,self.home,8301)
  p.unlink();p.symlink_to(self.root/'broker-password')
  with self.assertRaises(OSError):module.packet(self.root,self.home,8301)
 def test_wrong_home_stale_grant_and_control_secret_reference_refused(self):
  with self.assertRaises(ValueError):module.packet(self.root,self.home/'other',8301)
  self.write('mt5-session-authorization','{}')
  with self.assertRaises(Exception):module.packet(self.root,self.home,8301)
  self.cfg.credential_ref='api-token';self.write('account.json',self.cfg.model_dump_json())
  with self.assertRaises(ValueError):module.packet(self.root,self.home,8301)

 def test_actual_hung_child_is_killed_and_exclusive_lease_released(self):
  import time,fcntl
  start=time.monotonic()
  result=module.supervise([sys.executable,'-c','import time;time.sleep(60)'],{'port':1,'credentials':{'api-token':'test-only'}},self.home,startup_timeout=.1,health_timeout=.1,poll_interval=.02)
  self.assertEqual(result,70);self.assertLess(time.monotonic()-start,5)
  with (self.home/'engine-controller.lock').open('a') as lease:fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
 def test_standby_is_read_only_without_a_persisted_execution_grant(self):
  (self.root/'mt5-session-authorization').unlink()
  p=module.packet(self.root,self.home,8301,standby=True)
  self.assertTrue(p['standby']);self.assertIn('connect-read',p['credentials']['mt5-session-authorization'])
  self.cfg.enabled=True;self.write('account.json',self.cfg.model_dump_json())
  with self.assertRaises(ValueError):module.packet(self.root,self.home,8301,standby=True)

 def test_sdk_denied_standby_survives_another_sessions_open_gate_without_loading_sdk(self):
  from unittest.mock import patch
  with patch('execution_gates.mirrored_stop_active',return_value=False):
   result=module.supervise([sys.executable,'-c','import sys,time;sys.stdin.buffer.read();time.sleep(.1)'],{'standby':True,'port':1,'credentials':{'api-token':'test-only'}},self.home,startup_timeout=1,health_timeout=1,poll_interval=.02)
  self.assertEqual(result,70);self.assertNotIn('MetaTrader5',sys.modules)

 def test_consumed_grant_is_detected_before_sdk_boot_without_ledger_mutation(self):
  import sqlite3,hashlib
  binding=module.packet(self.root,self.home,8301);self.assertFalse(module.authorization_consumed(binding))
  grant=json.loads(binding['credentials']['mt5-session-authorization'])['message']
  with sqlite3.connect(self.home/'state.db') as db:
   db.execute('CREATE TABLE real_sdk_authorizations(id_hash TEXT PRIMARY KEY)')
   db.execute('INSERT INTO real_sdk_authorizations VALUES(?)',[hashlib.sha256(grant['authorization_id'].encode()).hexdigest()])
  self.assertTrue(module.authorization_consumed(binding));self.assertNotIn('MetaTrader5',sys.modules)
  self.write('mt5-session-authorization',make_grant(self.cfg,'a'*32,b'k'*32,'connect-read',60).decode())
  self.assertFalse(module.authorization_consumed(module.packet(self.root,self.home,8301)))
  with sqlite3.connect(self.home/'state.db') as db:self.assertEqual(db.execute('SELECT count(*) FROM real_sdk_authorizations').fetchone()[0],1)
