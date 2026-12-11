import sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from demo_worker import DemoAccount,create_demo_app
class DemoGateTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.calls=[]
  self.info=NS(login=1,server='DemoFixture',trade_mode=0)
  self.mt5=NS(initialize=lambda *a,**kw:True,account_info=lambda:self.info,terminal_info=lambda:NS(connected=True,path=r'C:\fixture',data_path=r'C:\fixture'),order_send=lambda r:self.calls.append(r),ACCOUNT_TRADE_MODE_DEMO=0)
  self.config=DemoAccount(broker='deriv',login=1,server='DemoFixture',terminal_path=r'C:\fixture\terminal64.exe',journal_path=str(Path(self.tmp.name)/'journal.db'),enabled=True,execution_approved=True)
  self.client=TestClient(create_demo_app(self.config,self.mt5,'test-only-broker-secret','a'*64,stop_checker=lambda:False));self.headers={'Authorization':'Bearer '+'a'*64};self.client.__enter__()
 def tearDown(self):self.client.__exit__(None,None,None);self.tmp.cleanup()
 def test_live_account_and_wrong_identity_never_submit(self):
  for info in [NS(login=1,server='DemoFixture',trade_mode=2),NS(login=2,server='DemoFixture',trade_mode=0)]:
   self.info=info;self.assertEqual(self.client.get('/healthz',headers=self.headers).status_code,503)
  self.assertEqual(self.calls,[])
 def test_authentication_disabled_gate_and_safe_demo_health(self):
  self.assertEqual(self.client.get('/healthz').status_code,401)
  self.assertEqual(self.client.get('/healthz',headers=self.headers).status_code,200)
  self.config.enabled=False;self.assertEqual(self.client.get('/healthz',headers=self.headers).status_code,503)
 def test_validation_redacts_credentials(self):
  r=self.client.post('/observer/sync-position',headers=self.headers,json={'password':'secret-not-in-errors'})
  self.assertEqual(r.status_code,422);self.assertNotIn('secret-not-in-errors',r.text)
 def test_private_exception_frames_exclude_credentials_and_fail_closed(self):
  def fail():raise RuntimeError('secret-not-in-errors')
  self.client.app.add_api_route('/diagnostic-failure',fail,methods=['GET','POST'])
  for method in ['GET','POST']:
   r=self.client.request(method,'/diagnostic-failure',headers=self.headers)
   self.assertEqual(r.status_code,503);self.assertEqual(r.json()['uncertain'],method=='POST');self.assertFalse(r.json()['retriable'])
   self.assertNotIn('secret-not-in-errors',r.text)
   evidence=Path(self.config.journal_path+'.request-error.json').read_text()
   self.assertNotIn('secret-not-in-errors',evidence);self.assertIn('RuntimeError',evidence)
  self.assertEqual(self.calls,[])
 def test_connection_cause_diagnostics_reject_arbitrary_uppercase_messages(self):
  def fail(*a,**kw):raise ValueError('SECRETUPPERCASE')
  self.mt5.initialize=fail
  self.assertEqual(self.client.get('/healthz',headers=self.headers).status_code,503)
  evidence=Path(self.config.journal_path+'.connection-error.json').read_text()
  self.assertNotIn('SECRETUPPERCASE',evidence);self.assertIn('ValueError',evidence)

 def test_readonly_status_on_disabled_worker_proves_password_without_execution(self):
  self.mt5.positions_get=lambda:();self.mt5.orders_get=lambda:()
  self.config.enabled=False;self.config.execution_approved=False
  payload={'login':1,'server':'DemoFixture','password':'test-only-broker-secret'}
  r=self.client.post('/v1/account-status',headers=self.headers,json=payload)
  self.assertEqual(r.status_code,200);self.assertTrue(r.json()['connected']);self.assertFalse(r.json()['execution_enabled'])
  self.assertNotIn('test-only-broker-secret',r.text)
  payload['password']='wrong-secret';r=self.client.post('/v1/account-status',headers=self.headers,json=payload)
  self.assertEqual(r.status_code,403);self.assertNotIn('wrong-secret',r.text)
  self.assertEqual(self.calls,[])
 def test_emergency_stop_blocks_even_approved_worker(self):
  client=TestClient(create_demo_app(self.config,self.mt5,'fixture','a'*64,stop_checker=lambda:True))
  r=client.post('/observer/sync-position',headers=self.headers,json={'password':'fixture'})
  self.assertEqual(r.status_code,503);self.assertFalse(r.json()['retriable']);self.assertFalse(r.json()['submission_started']);self.assertEqual(self.calls,[])
 def test_unreadable_root_owned_emergency_latch_is_closed(self):
  from unittest.mock import patch
  from demo_worker import emergency_stop_active
  with patch('demo_worker.Path.lstat',side_effect=PermissionError('fixture')):self.assertTrue(emergency_stop_active())

 def ready_sdk(self):
  self.info.trade_allowed=True;self.info.trade_expert=True
  self.mt5.positions_get=lambda:();self.mt5.orders_get=lambda:()
  self.mt5.terminal_info=lambda:NS(connected=True,path=r'C:\fixture',data_path=r'C:\fixture',trade_allowed=True,tradeapi_disabled=False)
 def test_status_samples_stop_once_and_never_returns_contradictory_flags(self):
  self.ready_sdk();samples=[]
  def stopped():samples.append(True);return len(samples)>1
  client=TestClient(create_demo_app(self.config,self.mt5,'fixture','a'*64,stop_checker=stopped))
  r=client.post('/v1/account-status',headers=self.headers,json=dict(login=1,server='DemoFixture',password='fixture'))
  self.assertEqual(r.status_code,200);self.assertEqual(len(samples),1);self.assertTrue(r.json()['execution_enabled']);self.assertFalse(r.json()['emergency_stop_active']);self.assertEqual(self.calls,[])
 def test_mid_snapshot_disconnect_and_permission_or_hold_block_capability(self):
  self.ready_sdk();calls=[];original=self.mt5.terminal_info
  def terminal():
   t=original();calls.append(True)
   if len(calls)>1:t.connected=False
   return t
  self.mt5.terminal_info=terminal
  r=self.client.post('/v1/account-status',headers=self.headers,json=dict(login=1,server='DemoFixture',password='test-only-broker-secret'))
  self.assertEqual(r.status_code,503);self.assertFalse(r.json()['connected'])
  self.mt5.terminal_info=original;self.info.trade_expert=False
  self.assertEqual(self.client.get('/observer/capabilities',headers=self.headers).status_code,503)
  self.info.trade_expert=True;self.assertEqual(self.client.get('/observer/capabilities',headers=self.headers).status_code,200)
  import sqlite3
  with sqlite3.connect(self.config.journal_path) as db:db.execute("INSERT INTO allocations(scope,account,source,magic,symbol,revision,phase) VALUES('fixture','fixture','fixture',1,'FIXTURE',1,'dispatching')")
  self.assertEqual(self.client.get('/observer/capabilities',headers=self.headers).status_code,503);self.assertEqual(self.calls,[])

 def test_explicit_account_symbol_mapping_preserves_source_authorization(self):
  from demo_worker import AccountRiskPolicy
  from unittest.mock import patch
  self.ready_sdk();self.config.risk_policy=AccountRiskPolicy(tenant_id='client:7',allowed_sources={'a'*64:['EURUSDm']},symbol_map={'EURUSD':'EURUSDm'},max_volume=1,max_exposure_lots=2,max_open_trades=10,max_daily_drawdown=5)
  payload=dict(mentorBotName='Fixture Mentor',login=1,server='DemoFixture',password='test-only-broker-secret',sourceKey='a'*64,revision=1,symbol='EURUSD',target=.1,sl=1,tp=2,maxVolume=1,maxOpenTrades=10,maxDailyDrawdown=5)
  with patch('demo_worker.synchronize',side_effect=lambda sdk,p,*args:{'success':True,'data':{'symbol':p.symbol}}) as sync:
   r=self.client.post('/observer/sync-position',headers=self.headers,json=payload);self.assertTrue(r.json()['success']);self.assertEqual(r.json()['data']['symbol'],'EURUSDm')
   r=self.client.post('/observer/sync-position',headers=self.headers,json={**payload,'sourceKey':'b'*64});self.assertEqual(r.status_code,403);self.assertEqual(sync.call_count,1)
  self.assertEqual(self.calls,[])

 def test_standby_rejects_sdk_routes_before_secret_resolution_even_with_open_stop_state(self):
  self.client.app.state.operational_mode='standby'
  self.mt5.initialize=lambda *a,**kw:self.fail('Standby must not initialize or claim SDK state')
  self.assertEqual(self.client.get('/livez',headers=self.headers).status_code,200)
  for path in ['/v1/account-status','/v1/account-snapshot','/v1/size-position','/observer/sync-position']:
   r=self.client.post(path,headers=self.headers,json={});self.assertEqual(r.status_code,503);self.assertEqual(r.json()['code'],'STANDBY_HAS_NO_SDK_CONTROLLER')
  self.assertEqual(self.client.post('/v1/account-status',json={}).status_code,401);self.assertEqual(self.calls,[])

 def test_atomic_sync_checks_credentials_and_all_gates_before_sync(self):
  from unittest.mock import patch
  self.ready_sdk();payload=dict(mentorBotName='Fixture Mentor',login=1,server='DemoFixture',password='test-only-broker-secret',sourceKey='a'*64,revision=1,symbol='EURUSD',target=.1,sl=0,tp=0,maxVolume=1)
  initialized=[];self.mt5.initialize=lambda *a,**k:initialized.append(1) or True
  def run(sdk,p,journal,connect,send):
   self.assertIsNone(connect(p.login,'unused',p.server));return {'success':True}
  with patch('demo_worker.synchronize',side_effect=run) as sync:
   r=self.client.post('/observer/sync-position-verified',headers=self.headers,json=payload);self.assertEqual(r.status_code,200);self.assertEqual(r.json()['atomic_capabilities']['version'],1);self.assertEqual(len(initialized),1)
   for changes in [dict(password='wrong'),dict(login=2)]:
    r=self.client.post('/observer/sync-position-verified',headers=self.headers,json={**payload,**changes});self.assertEqual(r.status_code,403)
   self.info.trade_expert=False;r=self.client.post('/observer/sync-position-verified',headers=self.headers,json=payload);self.assertEqual(r.status_code,503);self.assertFalse(r.json()['submission_started']);self.assertEqual(sync.call_count,1)
  self.assertEqual(self.calls,[])
 def test_atomic_sync_rejects_unresolved_journal_before_submission(self):
  import sqlite3
  from unittest.mock import patch
  self.ready_sdk();self.client.get('/observer/capabilities',headers=self.headers)
  with sqlite3.connect(self.config.journal_path) as db:db.execute("INSERT INTO allocations(scope,account,source,magic,symbol,revision,phase) VALUES('fixture','fixture','fixture',1,'FIXTURE',1,'dispatching')")
  payload=dict(mentorBotName='Fixture Mentor',login=1,server='DemoFixture',password='test-only-broker-secret',sourceKey='a'*64,revision=1,symbol='EURUSD',target=.1,sl=0,tp=0,maxVolume=1)
  with patch('demo_worker.synchronize') as sync:
   r=self.client.post('/observer/sync-position-verified',headers=self.headers,json=payload);self.assertEqual(r.status_code,503);self.assertFalse(r.json()['submission_started']);sync.assert_not_called()

 def test_atomic_pending_uses_same_fresh_credential_and_gate_contract(self):
  from unittest.mock import patch
  self.ready_sdk();payload=dict(mentorBotName='Fixture Mentor',login=1,server='DemoFixture',password='test-only-broker-secret',sourceKey='a'*64,revision=1,symbol='EURUSD',target=.1,sl=0,tp=0,maxVolume=1,orderType=2,price=1,state='active')
  with patch('demo_worker.synchronize_pending',return_value={'success':True}) as sync:
   r=self.client.post('/observer/sync-pending-verified',headers=self.headers,json=payload);self.assertEqual(r.status_code,200);self.assertTrue(r.json()['atomic_capabilities']['pendingOrders']);self.assertEqual(sync.call_count,1)
