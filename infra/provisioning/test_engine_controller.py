"""Controller sequencing against real private files/SQLite; host actions are synthetic."""
import importlib.util,json,sqlite3,tempfile,time,unittest,sys
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('controller',Path(__file__).with_name('engine-controller.py'));c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
class ControllerTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.base=Path(self.tmp.name);self.root=self.base/'private';self.state=self.base/'state';home=self.base/'first';home.mkdir()
  original=c.m.Enrollments;self.factory=lambda **kw:original(self.root,self.state,**kw);e=self.factory()
  cfg=dict(broker='deriv',login=1,server='Fixture',role='client',terminal_path='Z:'+str(home/'terminal/terminal64.exe').replace('/','\\'),journal_path='Z:'+str(home/'state.db').replace('/','\\'))
  e.add_existing('first',cfg,'SYNTHETIC',home=home,encryptor=lambda n,v,p:p.write_bytes(b'ENCRYPTED_TEST'),user_lookup=lambda _:NS(pw_dir=str(home),pw_uid=123))
  self.proof=dict(login=1,server='Fixture',broker='deriv',role='client',mode='demo',owner_kind='client',owner_id=7,verified_at=time.time(),owner_approved=True);e.bind_verified_owner(self.proof)
  cfg=json.loads((self.root/'first/account.json').read_text());cfg['risk_policy']=dict(tenant_id='client:7',allowed_sources={'a'*64:['EURUSD']},max_volume=1,max_exposure_lots=2,max_open_trades=5,max_daily_drawdown=5);c.m.atomic(self.root/'first/account.json',cfg)
  self.registry=self.base/'registry.json';self.registry.write_text(json.dumps({'accounts':e.bindings(lambda a:json.loads((self.root/a/'account.json').read_text()))}));e.close()
  self.journal=home/'engine-state.sqlite3';self.journal.write_bytes(b'IRREPLACEABLE_TEST_JOURNAL');self.commands=[]
 def run_controller(self,action,scope='connect-execute-demo',healthy=False,revoke_ok=False):
  def run(args,**kw):
   self.commands.append(args)
   return NS(returncode=0 if healthy and 'ea-account-terminal@first.service' in args else 3,stdout='active\n' if healthy and 'ea-account-terminal@first.service' in args else 'inactive\n') if args[:2]==['systemctl','is-active'] else NS(returncode=0,stdout=json.dumps([self.proof]).encode())
  def permissions(directory,home,**kw):
   if kw.get('revoke_only') and not revoke_ok:raise ValueError('Synthetic UI unavailable; cold fallback required')
   self.commands.append(['permissions-revoked' if kw.get('revoke_only') else 'permissions-after-owner-proof',str(directory)])
  with patch.object(c.m,'Enrollments',self.factory),patch.object(c,'REGISTRY',self.registry),patch.object(c,'private_file',lambda p:p.read_bytes()),patch.object(c,'emergency_stop_active',lambda:False),patch.object(c.m,'publish_runtime',lambda:None),patch('terminal_permission_authority.configure_in_service',permissions),patch.object(c.subprocess,'run',run),patch.object(sys,'argv',['controller',action,'--alias','first','--scope',scope,'--confirm-user-controlled-execution']):c.main()
 def test_stop_restores_readonly_and_standby_preserves_journal_and_allows_new_session(self):
  self.run_controller('start');
  permission=next(i for i,a in enumerate(self.commands) if a[0]=='permissions-after-owner-proof');proof=next(i for i,a in enumerate(self.commands) if a[0]=='/usr/bin/node');quiesce=next(i for i,a in enumerate(self.commands) if a[:2]==['systemctl','stop']);worker=next(i for i,a in enumerate(self.commands) if a[:2]==['systemctl','start'] and 'ea-engine-worker@first.service' in a);self.assertLess(proof,quiesce);self.assertLess(quiesce,permission);self.assertLess(permission,worker)
  terminal=next(i for i,a in enumerate(self.commands) if a==['systemctl','restart','ea-account-terminal@first.service']);self.assertLess(quiesce,terminal);self.assertLess(terminal,permission)
  self.assertTrue(json.loads((self.root/'first/account.json').read_text())['enabled'])
  self.run_controller('stop');cfg=json.loads((self.root/'first/account.json').read_text());self.assertFalse(cfg['enabled']);self.assertFalse(cfg['execution_approved']);self.assertTrue(json.loads(self.registry.read_text())['accounts'][0]['standby'])
  self.assertEqual(self.journal.read_bytes(),b'IRREPLACEABLE_TEST_JOURNAL')
  self.assertTrue(any(a[:2]==['systemctl','start'] and 'ea-account-readonly@first.service' in a and 'ea-engine-standby@first.service' in a for a in self.commands))
  restart=next(i for i,a in enumerate(self.commands) if a==['systemctl','restart','ea-account-terminal@first.service'])
  restore=next(i for i,a in enumerate(self.commands) if a[:2]==['systemctl','start'] and 'ea-account-readonly@first.service' in a)
  self.assertLess(restart,restore,'Execution Stop reloads the reviewed read-only terminal configuration before restoring SDK reader')
  self.run_controller('start');self.assertFalse(json.loads(self.registry.read_text())['accounts'][0]['standby'])
 def test_idle_stop_does_not_restart_an_unrelated_readonly_session(self):
  self.run_controller('stop');self.assertFalse(any(a[:2]==['systemctl','restart'] for a in self.commands));self.assertEqual(self.journal.read_bytes(),b'IRREPLACEABLE_TEST_JOURNAL')
 def test_wrong_mode_scope_cannot_enable_account(self):
  with self.assertRaises(ValueError):self.run_controller('start','connect-execute-live')
  self.assertFalse(json.loads((self.root/'first/account.json').read_text())['enabled'])

 def test_healthy_terminal_is_reused_after_reader_quiescence(self):
  self.run_controller('start',healthy=True)
  self.assertFalse(any(a[:2]==['systemctl','restart'] for a in self.commands))
  self.assertTrue(any(a[0]=='permissions-after-owner-proof' for a in self.commands))
  self.assertTrue(any(a[:2]==['systemctl','start'] and 'ea-engine-worker@first.service' in a for a in self.commands))

 def test_verified_permission_revocation_stops_without_restarting_healthy_terminal(self):
  self.run_controller('start');self.commands=[]
  spec=NS(loader=NS(exec_module=lambda module:None))
  policy=NS(cold_proof=lambda alias,cfg:dict(automated_trading_enabled=False))
  with patch.object(c.importlib.util,'spec_from_file_location',return_value=spec),patch.object(c.importlib.util,'module_from_spec',return_value=policy):self.run_controller('stop',revoke_ok=True)
  self.assertFalse(any(a[:2]==['systemctl','restart'] for a in self.commands))
  self.assertTrue(any(a[0]=='permissions-revoked' for a in self.commands));self.assertEqual(self.journal.read_bytes(),b'IRREPLACEABLE_TEST_JOURNAL')
  cfg=json.loads((self.root/'first/account.json').read_text());self.assertFalse(cfg['enabled']);self.assertFalse(cfg['execution_approved'])

class ForwardedOwnershipTests(unittest.TestCase):
 def test_fresh_root_snapshot_is_bounded_and_still_requires_exact_enrollment(self):
  value=dict(protocol='ea-fresh-start-owner-v1',observed_at=200,owner_kind='client',owner_id=7,owned=[dict(login=1,server='Fixture')])
  rows=c.forwarded_ownership(value,'client',7,201);self.assertEqual(rows[0]['owner_id'],7)
  cfg=NS(login=2,server='Fixture',role='client');self.assertFalse(c.owned_assignment(rows,cfg,'client',7))
  for change in [dict(observed_at=190),dict(observed_at=220),dict(owner_id=8),dict(owner_kind='mentor'),dict(owned=[dict(login=True,server='Fixture')])]:
   with self.assertRaises(ValueError):c.forwarded_ownership(value|change,'client',7,201)
