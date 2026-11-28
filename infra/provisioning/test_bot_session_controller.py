"""Real approval validation/private fixtures; host/SDK actions are explicitly synthetic."""
import hashlib,hmac,importlib.util,json,os,sys,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('bot_controller',Path(__file__).with_name('bot-session-controller.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ApprovalTests(unittest.TestCase):
 def config(self):return m.DemoAccount(broker='xm',login=1,server='FixtureDemo',terminal_path='Z:\\fixture\\terminal64.exe',journal_path='Z:\\fixture\\journal.db',risk_policy=dict(tenant_id='client:7',allowed_sources={'a'*64:['EURUSD']},max_volume=.1,max_exposure_lots=.2,max_open_trades=2,max_daily_drawdown=1))
 def frame(self,cfg,**changes):
  msg=dict(protocol='ea-bot-demo-approval-v1',confirmed=True,owner_id=7,mentor_id=8,assignment_digest=m.assignment_digest(cfg,'f'*32),issued_at=100,expires_at=400,max_session_seconds=300);msg.update(changes)
  return dict(message=msg,mac=hmac.new(b'k'*32,b'ea-bot-demo-approval\0'+json.dumps(msg,sort_keys=True,separators=(',',':')).encode(),hashlib.sha256).hexdigest())
 def test_valid_demo_approval_is_bounded_by_absolute_expiry(self):
  c=self.config();self.assertEqual(m.approved_seconds(c,7,self.frame(c),b'k'*32,'f'*32,200),200)
 def test_tampered_expired_future_wrong_owner_live_or_policy_change_denied(self):
  c=self.config()
  for cfg,owner,frame in [(c,9,self.frame(c)),(c,7,self.frame(c,expires_at=199)),(c,7,self.frame(c,issued_at=201)),(c,7,self.frame(c,expires_at=8000)),(c.model_copy(update={'account_mode':'live'}),7,self.frame(c)),(c.model_copy(update={'risk_policy':None}),7,self.frame(c))]:
   with self.assertRaises(Exception):m.approved_seconds(cfg,owner,frame,b'k'*32,'f'*32,200)
  f=self.frame(c);f['message']['max_session_seconds']=3600
  with self.assertRaises(Exception):m.approved_seconds(c,7,f,b'k'*32,'f'*32,200)
class LifecycleTests(ApprovalTests):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);d=self.root/'first';d.mkdir();cfg=self.config();self.cfg=cfg
  (d/'account.json').write_text(cfg.model_dump_json());(d/'gateway-id').write_text('f'*32);(d/'mt5-session-verifier-key.cred').write_bytes(b'ENCRYPTED_FIXTURE');(d/'bot-demo-approval.json').write_text(json.dumps(self.frame(cfg)));self.journal=d/'journal.db';self.journal.write_bytes(b'IRREPLACEABLE_JOURNAL')
  self.actions=[];self.finished=[];self.current=True;self.workers=set();self.copy=False
  outer=self
  class Fake(m.Controller):
   def aliases(self,owner):return ['first']
   def db(self,action,**fields):
    if action=='claim':return {'claimed':True}
    if action=='authorize':return {'owner_id':7,'mentor_id':8,'owned':[{'login':'1','server':'FixtureDemo'}]}
    if action=='latest':return {'latest':outer.current}
    if action=='watch':return getattr(outer,'watch_rows',[])
    if action=='finish':outer.finished.append(fields);return {'applied':outer.current}
    if action=='heartbeat':return {}
    raise AssertionError(action)
   def active(self,unit):return outer.copy if unit=='ea-copy-engine' else unit.removeprefix('ea-engine-worker@') in outer.workers
   def quiesce_if_empty(self):
    if not outer.workers:outer.copy=False
   def stop_accounts(self,aliases):outer.actions.append(('stop',tuple(aliases)));outer.workers.difference_update(aliases)
   def command(self,args,timeout=120):
    outer.actions.append(tuple(args))
    if 'engine-controller.py' in ' '.join(args) and 'start' in args:outer.workers.add('first')
    if args[:3]==['systemctl','start','ea-copy-engine']:outer.copy=True
    return NS(stdout=b'success\n',returncode=0)
  self.c=Fake(Path('/fixture/helper'),run=lambda *a,**k:NS(stdout=(b'k'*32).hex().encode(),returncode=0),clock=lambda:200,account_root=self.root)
  self.job={'id':'fixture-command','owner_id':7,'action':'start','state':'pending'}
 def execute(self):
  with patch.object(m,'private_file',lambda p:Path(p).read_bytes()),patch.object(m,'emergency_stop_active',lambda:False),patch.dict(os.environ,EA_BOT_EXECUTION_ENABLED='1'):self.c.process(self.job)
  self.assertEqual(self.journal.read_bytes(),b'IRREPLACEABLE_JOURNAL')
 def test_start_orders_worker_permit_then_consumer_before_active_ack(self):
  self.execute();self.assertEqual(self.finished[-1]['state'],'active');self.assertTrue(self.copy);self.assertIn('first',self.workers);self.assertTrue(any('connect-execute-demo' in a for a in self.actions));self.assertFalse(any('order_send' in str(a) for a in self.actions))
 def test_stop_does_not_require_a_new_approval_or_broker_connection(self):
  self.job['action']='stop';(self.root/'first/bot-demo-approval.json').unlink();self.workers.add('first');self.execute();self.assertEqual(self.finished[-1]['state'],'stopped');self.assertFalse(self.workers)
 def test_claimed_request_after_crash_holds_without_replaying_start(self):
  self.job['state']='claimed';self.workers.add('first');self.execute();self.assertEqual(self.finished[-1]['state'],'held');self.assertFalse(self.workers);self.assertFalse(self.copy)
 def test_missing_approval_does_not_start_worker(self):
  (self.root/'first/bot-demo-approval.json').unlink();self.execute();self.assertEqual(self.finished[-1]['errorCode'],'DEMO_APPROVAL_REQUIRED');self.assertFalse(self.copy)
 def test_newer_stop_supersedes_pending_start(self):
  self.current=False;self.execute();self.assertFalse(self.workers);self.assertFalse(self.copy)
 def test_expiry_stops_actual_owned_workers_and_persists_expired_state(self):
  self.watch_rows=[dict(owner_id=7,command_id='fixture-command',state='active',aliases=['first'],expires_at=199)];self.workers.add('first');self.copy=True
  with patch.object(m,'emergency_stop_active',lambda:False):self.c.watch()
  self.assertFalse(self.workers);self.assertEqual(self.finished[-1]['state'],'expired')
if __name__=='__main__':unittest.main()
