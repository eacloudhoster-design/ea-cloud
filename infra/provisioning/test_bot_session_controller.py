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
 def test_generic_live_approval_requires_matching_mode_and_separate_live_consent(self):
  cfg=self.config().model_copy(update={'account_mode':'live'})
  def frame(**changes):
   msg=self.frame(cfg)['message'];msg.update(protocol='ea-bot-execution-approval-v1',account_mode='live',live_execution_confirmed=True);msg.update(changes)
   return dict(message=msg,mac=hmac.new(b'k'*32,b'ea-bot-execution-approval\0'+json.dumps(msg,sort_keys=True,separators=(',',':')).encode(),hashlib.sha256).hexdigest())
  self.assertEqual(m.approved_seconds(cfg,7,frame(),b'k'*32,'f'*32,200),200)
  for invalid in [frame(account_mode='demo'),frame(live_execution_confirmed=False),self.frame(cfg)]:
   with self.assertRaises(Exception):m.approved_seconds(cfg,7,invalid,b'k'*32,'f'*32,200)
class LifecycleTests(ApprovalTests):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);d=self.root/'first';d.mkdir();cfg=self.config();self.cfg=cfg
  (d/'account.json').write_text(cfg.model_dump_json());(d/'gateway-id').write_text('f'*32);(d/'mt5-session-verifier-key.cred').write_bytes(b'ENCRYPTED_FIXTURE');(d/'bot-demo-approval.json').write_text(json.dumps(self.frame(cfg)));self.journal=d/'journal.db';self.journal.write_bytes(b'IRREPLACEABLE_JOURNAL')
  self.actions=[];self.finished=[];self.current=True;self.workers=set();self.copy=False;self.owned_aliases=['first'];self.capabilities={};self.revoked=False;self.heartbeats=0
  outer=self
  class Fake(m.Controller):
   def aliases(self,owner):return outer.owned_aliases
   def capability(self,alias):return outer.capabilities.get(alias,True)
   def db(self,action,**fields):
    if action=='claim':return {'claimed':True}
    if action=='poll':return [outer.job] if outer.current else []
    if action=='validate-active' and outer.revoked:raise m.Held('OWNER_SESSION_UNAVAILABLE')
    if action in ('authorize','validate-active'):return {'owner_id':7,'mentor_id':8,'owned':[{'login':str(i+1),'server':'FixtureDemo'} for i,_ in enumerate(outer.owned_aliases)]}
    if action=='latest':return {'latest':outer.current}
    if action=='watch':return getattr(outer,'watch_rows',[])
    if action=='finish':outer.finished.append(fields);return {'applied':outer.current}
    if action=='heartbeat':outer.heartbeats+=1;return {}
    raise AssertionError(action)
   def active(self,unit):return outer.copy if unit=='ea-copy-engine' else unit.removeprefix('ea-engine-worker@') in outer.workers
   def quiesce_if_empty(self):
    if not outer.workers:outer.copy=False
   def stop_accounts(self,aliases):outer.actions.append(('stop',tuple(aliases)));outer.workers.difference_update(aliases)
   def command(self,args,timeout=120,**kwargs):
    outer.actions.append(tuple(args))
    if 'engine-controller.py' in ' '.join(args) and 'start' in args:outer.workers.add(args[args.index('--alias')+1])
    if args[:3]==['systemctl','start','ea-copy-engine']:outer.copy=True
    return NS(stdout=b'success\n',returncode=0)
  self.c=Fake(Path('/fixture/helper'),run=lambda *a,**k:NS(stdout=(b'k'*32).hex().encode(),returncode=0),clock=lambda:200,account_root=self.root,diagnostic_root=self.root,command_lock_root=self.root/'command-locks')
  self.job={'id':'fixture-command','owner_id':7,'action':'start','state':'pending'}
 def execute(self):
  with patch.object(m,'private_file',lambda p:Path(p).read_bytes()),patch.object(m,'emergency_stop_active',lambda:False),patch.dict(os.environ,EA_BOT_EXECUTION_ENABLED='1'):self.c.process(self.job)
  self.assertEqual(self.journal.read_bytes(),b'IRREPLACEABLE_JOURNAL')
 def test_start_orders_worker_permit_then_consumer_before_active_ack(self):
  self.execute();self.assertEqual(self.finished[-1]['state'],'active');self.assertTrue(self.copy);self.assertIn('first',self.workers);self.assertTrue(any('connect-execute-demo' in a for a in self.actions));self.assertFalse(any('order_send' in str(a) for a in self.actions))
 def test_live_permit_start_preserves_shared_consumer_and_other_workers(self):
  self.copy=True;self.workers.add('unrelated-peer')
  with patch.dict(os.environ,EA_COPY_LIVE_PERMIT='1'):self.execute()
  self.assertEqual(self.finished[-1]['state'],'active');self.assertIn('unrelated-peer',self.workers)
  self.assertFalse(any(a[:3] in [('systemctl','stop','ea-copy-engine'),('systemctl','restart','ea-copy-engine')] for a in self.actions))
 def test_stop_does_not_require_a_new_approval_or_broker_connection(self):
  self.job['action']='stop';(self.root/'first/bot-demo-approval.json').unlink();self.workers.add('first');self.execute();self.assertEqual(self.finished[-1]['state'],'stopped');self.assertFalse(self.workers)
 def test_claimed_request_after_crash_holds_without_replaying_start(self):
  self.job['state']='claimed';self.workers.add('first');self.execute();self.assertEqual(self.finished[-1]['state'],'held');self.assertFalse(self.workers);self.assertFalse(self.copy)
 def test_claimed_stop_after_crash_completes_idempotently(self):
  self.job.update(state='claimed',action='stop');self.workers.add('first');self.execute();self.assertEqual(self.finished[-1]['state'],'stopped');self.assertFalse(self.workers);self.assertFalse(self.copy)
 def test_missing_approval_does_not_start_worker(self):
  (self.root/'first/bot-demo-approval.json').unlink();self.execute();self.assertEqual(self.finished[-1]['errorCode'],'DEMO_APPROVAL_REQUIRED');self.assertFalse(self.copy)
 def test_newer_stop_supersedes_pending_start(self):
  self.current=False;self.execute();self.assertFalse(self.workers);self.assertFalse(self.copy)
 def test_expiry_stops_actual_owned_workers_and_persists_expired_state(self):
  self.watch_rows=[dict(owner_id=7,command_id='fixture-command',state='active',aliases=['first'],expires_at=199)];self.workers.add('first');self.copy=True
  with patch.object(m,'emergency_stop_active',lambda:False):self.c.watch()
  self.assertFalse(self.workers);self.assertEqual(self.finished[-1]['state'],'expired')
 def second_account(self):
  self.owned_aliases.append('second');d=self.root/'second';d.mkdir();cfg=self.cfg.model_copy(update={'login':2})
  for name,value in [('account.json',cfg.model_dump_json()),('gateway-id','f'*32),('mt5-session-verifier-key.cred','ENCRYPTED_FIXTURE'),('bot-demo-approval.json',json.dumps(self.frame(cfg)))]: (d/name).write_text(value)
 def test_every_selected_follower_requires_real_capability_before_permit(self):
  self.second_account();self.capabilities['second']=False;self.c.clock=iter([200]*8+[260]*30).__next__
  with patch.object(m.time,'sleep',lambda _:None):self.execute()
  self.assertEqual(self.finished[-1]['state'],'blocked');self.assertFalse(self.workers);self.assertFalse(self.copy)
  self.assertFalse(any('copy-session-authority.py' in str(a) for a in self.actions))
 def test_multiple_follower_ack_includes_every_approved_account(self):
  self.second_account();self.execute();self.assertEqual(self.finished[-1]['aliases'],['first','second']);self.assertEqual(self.workers,{'first','second'})
 def test_logout_revocation_stops_owner_worker_and_quiesces_empty_copier(self):
  self.watch_rows=[dict(owner_id=7,command_id='fixture-command',state='active',aliases=['first'],expires_at=350)];self.workers.add('first');self.copy=True;self.revoked=True
  with patch.object(m,'emergency_stop_active',lambda:False):self.c.watch()
  self.assertFalse(self.workers);self.assertFalse(self.copy);self.assertEqual(self.finished[-1]['errorCode'],'OWNER_SESSION_UNAVAILABLE')
 def test_active_heartbeat_requires_owner_revalidation_and_account_binding(self):
  self.watch_rows=[dict(owner_id=7,command_id='fixture-command',state='active',aliases=['first'],expires_at=350)];self.workers.add('first');self.copy=True
  with patch.object(m,'private_file',lambda p:Path(p).read_bytes()),patch.object(m,'emergency_stop_active',lambda:False):self.c.watch()
  self.assertEqual(self.heartbeats,1);self.assertFalse(self.finished)
 def recovery_fixture(self,expiry=300):
  from session_authority import make_grant
  cfg=self.cfg.model_copy(update={'enabled':True,'execution_approved':True});d=self.root/'first';(d/'account.json').write_text(cfg.model_dump_json())
  (d/'mt5-session-authorization').write_bytes(make_grant(cfg,'f'*32,b'k'*32,'connect-execute-demo',100,now=200000))
  self.watch_rows=[dict(owner_id=7,command_id='fixture-command',state='active',aliases=['first'],expires_at=350)];self.workers.add('first');self.copy=False
  permit=json.dumps(dict(protocol='ea-copy-session-v1',confirmed=True,issued_at=190,expires_at=expiry,accounts=[dict(login=1,server='FixtureDemo',owner_id=7)])).encode()
  command=self.c.command
  self.c.command=lambda args,**kw:NS(stdout=(b'k'*32).hex().encode()) if args[0]=='systemd-creds' else command(args,**kw)
  return lambda p:permit if str(p)=='/etc/ea-cloud/copy-engine/authorization.json' else Path(p).read_bytes()
 def test_consumer_recovery_reuses_signed_grants_without_restarting_workers(self):
  read=self.recovery_fixture()
  with patch.object(m,'private_file',read),patch.object(m,'emergency_stop_active',lambda:False),patch.dict(os.environ,EA_BOT_EXECUTION_ENABLED='1'):self.c.watch()
  self.assertTrue(self.copy);self.assertEqual(self.workers,{'first'});self.assertEqual(self.heartbeats,1);self.assertFalse(self.finished)
  self.assertFalse(any('session_authority.py' in str(a) or 'engine-controller.py' in str(a) for a in self.actions))
 def test_consumer_recovery_cannot_renew_expired_permit(self):
  read=self.recovery_fixture(expiry=199)
  with patch.object(m,'private_file',read),patch.object(m,'emergency_stop_active',lambda:False),patch.dict(os.environ,EA_BOT_EXECUTION_ENABLED='1'):self.c.watch()
  self.assertFalse(self.workers);self.assertFalse(self.copy);self.assertEqual(self.finished[-1]['state'],'held')
 def test_consumer_recovery_never_starts_without_sdk_capability(self):
  read=self.recovery_fixture();self.capabilities['first']=False
  with patch.object(m,'private_file',read),patch.object(m,'emergency_stop_active',lambda:False),patch.dict(os.environ,EA_BOT_EXECUTION_ENABLED='1'):self.c.watch()
  self.assertFalse(self.copy);self.assertFalse(self.workers);self.assertEqual(self.finished[-1]['errorCode'],'WORKER_SESSION_UNAVAILABLE')
 def test_stop_supersedes_automatic_consumer_recovery(self):
  read=self.recovery_fixture();self.current=False
  with patch.object(m,'private_file',read),patch.object(m,'emergency_stop_active',lambda:False),patch.dict(os.environ,EA_BOT_EXECUTION_ENABLED='1'):self.c.watch()
  self.assertFalse(self.copy);self.assertFalse(self.workers)
  self.assertFalse(any(tuple(a[:3])==('systemctl','start','ea-copy-engine') for a in self.actions))
class PermitRetirementTests(unittest.TestCase):
 def test_stop_retires_permit_after_copier_has_already_exited(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);permit=root/'authorization.json';permit.write_text('retained audit permit')
   c=m.Controller(root/'helper');c.active=lambda unit:False
   c.command=lambda *a,**k:self.fail('Inactive copier must not be started or stopped')
   with patch.object(m,'private_file',return_value=b'{"accounts":[]}'),patch.object(m,'Path',side_effect=lambda value:root/Path(value).name):c.quiesce_if_empty()
   self.assertFalse(permit.exists());retired=list(root.glob('retired-*.json'));self.assertEqual(len(retired),1);self.assertEqual(retired[0].read_text(),'retained audit permit')
 def test_active_peer_preserves_existing_permit(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);permit=root/'authorization.json';permit.write_text('peer permit')
   c=m.Controller(root/'helper');c.active=lambda unit:False
   registry=b'{"accounts":[{"role":"client","standby":false,"enrollment_state":"owned_session"}]}'
   with patch.object(m,'private_file',return_value=registry),patch.object(m,'Path',side_effect=lambda value:root/Path(value).name):c.quiesce_if_empty()
   self.assertEqual(permit.read_text(),'peer permit')

class StopOrderingTests(unittest.TestCase):
 def test_sdk_revocation_precedes_bookkeeping_for_all_selected_accounts(self):
  calls=[];c=m.Controller(Path('/fixture/helper'));c.command=lambda args,timeout=120:calls.append((args,timeout))
  c.stop_accounts(['first','second'])
  self.assertEqual(calls[0],(['systemctl','stop','ea-engine-worker@first.service','ea-engine-worker@second.service'],30))
  self.assertEqual([x[0][-1] for x in calls[1:]],['first','second'])
 def test_bookkeeping_failure_occurs_after_sdk_revocation(self):
  calls=[];c=m.Controller(Path('/fixture/helper'))
  def command(args,timeout=120):
   calls.append(args)
   if args[0]!='systemctl':raise TimeoutError('synthetic bookkeeping stall')
  c.command=command
  with self.assertRaises(TimeoutError):c.stop_accounts(['first'])
  self.assertEqual(calls[0],['systemctl','stop','ea-engine-worker@first.service'])
 def test_invalid_alias_cannot_select_other_units(self):
  calls=[];c=m.Controller(Path('/fixture/helper'));c.command=lambda *a,**k:calls.append(a)
  with self.assertRaises(m.Held):c.stop_accounts(['first','bad.service'])
  self.assertEqual(calls,[])

class StopPriorityTests(unittest.TestCase):
 def test_queued_stop_runs_before_failing_watch_and_start_does_not_run(self):
  c=m.Controller(Path('/fixture/helper'));actions=[]
  c.db=lambda action:[{'action':'start'},{'action':'stop'}]
  c.process=lambda job:actions.append(job['action'])
  def watch():actions.append('watch');raise m.Held('synthetic watch failure')
  c.watch=watch
  with self.assertRaises(m.Held):c.cycle()
  self.assertEqual(actions,['stop','watch'])
 def test_start_is_processed_only_after_successful_watch(self):
  c=m.Controller(Path('/fixture/helper'));actions=[]
  c.db=lambda action:[{'action':'start'},{'action':'stop'}]
  c.process=lambda job:actions.append(job['action']);c.watch=lambda:actions.append('watch')
  c.cycle();self.assertEqual(actions,['stop','watch','start'])

class IndependentStopTests(unittest.TestCase):
 def test_stop_consumer_cannot_execute_starts_or_watch(self):
  c=m.Controller(Path('/fixture/helper'));actions=[]
  c.db=lambda action:[{'action':'start'},{'action':'stop'},{'action':'start'}]
  c.process=lambda job:actions.append(job['action']);c.watch=lambda:self.fail('Stop-only consumer must not watch or recover execution')
  c.stop_cycle();self.assertEqual(actions,['stop'])

class StopProcessTests(unittest.TestCase):
 def test_stop_terminates_running_fixture_before_bookkeeping(self):
  import subprocess,time
  child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])
  self.addCleanup(lambda:child.poll() is None and child.kill())
  temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
  c=m.Controller(Path('/fixture/helper'),command_lock_root=Path(temporary.name));c.aliases=lambda owner:['fixture'];c.quiesce_if_empty=lambda:None
  c.db=lambda action,**fields:{'claimed':True} if action=='claim' else {'applied':True}
  def command(args,timeout=120):
   if args[0]=='systemctl':
    self.assertEqual(args,['systemctl','stop','ea-engine-worker@fixture.service']);child.terminate();child.wait(timeout=2)
   else:self.assertIsNotNone(child.poll(),'SDK must stop before enrollment bookkeeping')
  c.command=command;started=time.monotonic();c.process({'id':'fixture-stop','owner_id':7,'action':'stop','state':'pending'})
  self.assertIsNotNone(child.poll());self.assertLess(time.monotonic()-started,2)

class SharedCommandLockTests(unittest.TestCase):
 def test_consumers_do_not_process_same_command_concurrently_and_crash_lock_is_released(self):
  import threading
  with tempfile.TemporaryDirectory() as folder:
   entered=threading.Event();release=threading.Event();calls=[]
   one=m.Controller(Path('/fixture/helper'),command_lock_root=Path(folder));two=m.Controller(Path('/fixture/helper'),command_lock_root=Path(folder))
   def slow(job):calls.append('first');entered.set();release.wait(timeout=2)
   one._process=slow;two._process=lambda job:calls.append('second')
   job={'id':'fixture-shared','state':'pending','action':'stop','owner_id':7};thread=threading.Thread(target=one.process,args=(job,));thread.start();self.assertTrue(entered.wait(timeout=2));two.process(job);self.assertEqual(calls,['first']);release.set();thread.join(timeout=2);two.process(job);self.assertEqual(calls,['first','second'])
 def test_account_lock_serializes_start_with_scanner_but_does_not_block_stop(self):
  with tempfile.TemporaryDirectory() as folder:
   one=m.Controller(Path('/fixture/helper'),command_lock_root=Path(folder));two=m.Controller(Path('/fixture/helper'),command_lock_root=Path(folder))
   calls=[];two.aliases=lambda owner:['fixture'];two._process=lambda job:calls.append(job['action'])
   with one.account_lifecycle('fixture'):
    two.process({'id':'start','state':'pending','action':'start','owner_id':7})
    self.assertEqual(calls,[])
    two.process({'id':'stop','state':'pending','action':'stop','owner_id':7});self.assertEqual(calls,['stop'])
   two.process({'id':'start','state':'pending','action':'start','owner_id':7});self.assertEqual(calls,['stop','start'])
 def test_stale_claimed_job_cannot_stop_a_new_session(self):
  with tempfile.TemporaryDirectory() as folder:
   c=m.Controller(Path('/fixture/helper'),command_lock_root=Path(folder));c.db=lambda action:[];c._process=lambda job:self.fail('Stale command must not touch SDK')
   c.process({'id':'old-stop','state':'claimed'})


class ProductionPermitRefreshTests(unittest.TestCase):
 def test_authenticated_recovery_refreshes_consumer_from_existing_lease_without_sdk_issuance(self):
  c=m.Controller(Path('/fixture/helper'),clock=lambda:100);calls=[]
  c.db=lambda action,**fields:calls.append(action) or {}
  c.command=lambda args,timeout:calls.append(args)
  with patch.dict(os.environ,{'EA_BOT_AUTHORIZATION_MODE':'authenticated','EA_BOT_AUTHORIZATION_DEADLINE':'250'}):
   self.assertTrue(c.refresh_copy_permit(dict(command_id='fixture',owner_id=7,expires_at=300)))
  self.assertEqual(calls[0],'validate-active');self.assertEqual(calls[1][1],str(m.ROOT/'infra/linux/copy-session-authority.py'));self.assertIn('150',calls[1]);self.assertNotIn('session_authority.py',' '.join(calls[1]))
 def test_expired_original_authority_cannot_refresh_a_consumer_permit(self):
  c=m.Controller(Path('/fixture/helper'),clock=lambda:300);c.db=lambda *a,**k:{};c.command=lambda *a,**k:self.fail('No issuer after expiry')
  with patch.dict(os.environ,{'EA_BOT_AUTHORIZATION_MODE':'authenticated'}):
   with self.assertRaises(m.Held):c.refresh_copy_permit(dict(command_id='fixture',owner_id=7,expires_at=299))

class ProductionExecutionGateTests(unittest.TestCase):
 def test_disabled_platform_cannot_renew_and_retires_an_active_runtime(self):
  c=m.Controller(Path('/fixture/helper'));events=[]
  c.db=lambda action,**kw:[dict(state='active',aliases=['fixture'],command_id='original',owner_id=7)] if action=='watch' else self.fail('Disabled controller must not request new authority')
  c.stop_accounts=lambda aliases:events.append(('stop',aliases));c.quiesce_if_empty=lambda:None;c.finish=lambda job,state,aliases,code:events.append(('finish',state))
  with patch.dict(os.environ,{'EA_BOT_AUTHORIZATION_MODE':'authenticated','EA_BOT_EXECUTION_ENABLED':'0'}):
   c.watch()
   with self.assertRaises(m.Held):c.renew_active(dict(command_id='original',owner_id=7),{})
  self.assertEqual(events,[('stop',['fixture']),('finish','held')])

class RenewalTransportTests(unittest.TestCase):
 setUp=LifecycleTests.setUp
 config=ApprovalTests.config
 frame=ApprovalTests.frame
 def test_transient_in_place_renewal_failure_preserves_only_old_valid_lease(self):
  import urllib.error
  self.workers.add('first');self.copy=True;self.watch_rows=[dict(command_id='fixture-command',owner_id=7,state='active',aliases=['first'],expires_at=300,copying_enabled=True)]
  with patch.object(self.c,'renew_active',side_effect=urllib.error.URLError('fixture timeout')),patch.object(m,'emergency_stop_active',return_value=False),patch.dict(os.environ,EA_BOT_AUTHORIZATION_MODE='authenticated',EA_BOT_EXECUTION_ENABLED='1'):
   self.c.watch()
  self.assertEqual(self.workers,{'first'});self.assertTrue(self.copy);self.assertFalse(self.finished);self.assertEqual(self.heartbeats,1)
 def test_consumer_renewal_outage_is_retryable_without_extending_unconfirmed_permission(self):
  import subprocess
  self.copy=True;row=dict(command_id='fixture-command',owner_id=7)
  with patch.object(self.c,'command',side_effect=subprocess.CalledProcessError(1,['fixture-issuer'])):
   with self.assertRaisesRegex(m.Held,'WORKER_SESSION_UNAVAILABLE'):self.c.refresh_renewed_consumer(row,[300])
  self.assertTrue(self.copy);self.assertFalse(self.finished)
 def test_newer_stop_still_supersedes_renewal_consumer_refresh(self):
  self.copy=True;self.current=False
  with self.assertRaisesRegex(m.Held,'SESSION_SUPERSEDED'):self.c.refresh_renewed_consumer(dict(command_id='fixture-command',owner_id=7),[300])
 def test_expired_authenticated_lease_uses_fresh_handover_instead_of_failed_in_place_extension(self):
  self.workers.add('first');self.copy=True;self.watch_rows=[dict(command_id='fixture-command',owner_id=7,state='active',aliases=['first'],expires_at=199,copying_enabled=True)]
  original=self.c.db;renewed={'id':'fresh-command','owner_id':7,'action':'start','state':'pending'};processed=[]
  def db(action,**fields):
   if action=='renew':return renewed
   value=original(action,**fields)
   return {**value,'credentialHash':'f'*64} if action=='validate-active' else value
  with patch.object(self.c,'db',side_effect=db),patch.object(self.c,'process',side_effect=processed.append),patch.object(self.c,'renew_active',side_effect=AssertionError('Expired lease cannot be extended in place')),patch.object(m,'emergency_stop_active',return_value=False),patch.dict(os.environ,EA_BOT_AUTHORIZATION_MODE='authenticated',EA_BOT_EXECUTION_ENABLED='1'):
   self.c.watch()
  self.assertEqual(processed,[renewed]);self.assertFalse(self.workers);self.assertFalse(self.finished)

class CapabilityReadinessTests(unittest.TestCase):
 def test_durable_hold_is_explicit_and_transient_unavailability_is_retryable(self):
  import io,urllib.error
  cfg=ApprovalTests().config()
  for holds in [0,1]:
   requests=[]
   def request(req,timeout):
    requests.append(req.full_url)
    if len(requests)==1:raise urllib.error.HTTPError(req.full_url,503,'Unavailable',{},io.BytesIO(b'{}'))
    return io.BytesIO(json.dumps({'journal_holds':holds}).encode())
   c=m.Controller(Path('/fixture/helper'),run=lambda *a,**k:NS(stdout=b'fixture-password',returncode=0),account_root=Path('/fixture/accounts'))
   with patch.object(m,'private_file',lambda p:cfg.model_dump_json().encode() if p.name=='account.json' else b'fixture-token'),patch.object(m.urllib.request,'build_opener',return_value=NS(open=request)):
    if holds:
     with self.assertRaisesRegex(m.Held,'EXECUTION_RECOVERY_REQUIRED'):c.capability('fixture')
    else:self.assertFalse(c.capability('fixture'))
   self.assertEqual(len(requests),2);self.assertTrue(requests[1].endswith('/observer/account-status'))

class IndependentReadinessTests(LifecycleTests):
 def test_only_current_authorized_healthy_sessions_receive_heartbeats(self):
  c=self.c;c.clock=lambda:200
  rows=[dict(owner_id=7,command_id='active-command',aliases=['first'],expires_at=400,copying_enabled=True,proof=dict(mentor_id=8,owned=[dict(login='1',server='FixtureDemo')]))]
  calls=[]
  c.db=lambda action,**kw: rows if action=='active-owner-snapshots' else calls.append((action,kw))
  c.active=lambda unit:True
  c.capability=lambda alias:True
  permit=dict(protocol='ea-copy-session-v1',confirmed=True,issued_at=100,expires_at=400,accounts=[dict(login=1,server='FixtureDemo',owner_id=7)])
  def read(p):return json.dumps(permit).encode() if str(p)=='/etc/ea-cloud/copy-engine/authorization.json' else p.read_bytes()
  with patch.dict(os.environ,EA_BOT_AUTHORIZATION_MODE='authenticated'),patch.object(m,'private_file',read),patch.object(m,'emergency_stop_active',lambda:False):
   c.readiness_cycle();self.assertEqual(calls,[('heartbeat-batch',{'sessions':[dict(owner_id=7,command_id='active-command')]})])
   for key,value in [('copying_enabled',False),('expires_at',199),('proof',dict(mentor_id=999,owned=[dict(login='1',server='FixtureDemo')]))]:
    old=rows[0][key];rows[0][key]=value;calls.clear();c.readiness_cycle();self.assertEqual(calls,[]);rows[0][key]=old
   c.capability=lambda alias:False;calls.clear();c.readiness_cycle();self.assertEqual(calls,[])
 def test_stale_source_does_not_report_readiness(self):
  c=self.c;c.clock=lambda:200
  self.assertFalse(c.source_ready(dict(sourceObservers=[])))
  self.assertFalse(c.source_ready(dict(sourceObservers=[dict(copy_enabled=True,history_healthy=True,last_heartbeat_at='1970-01-01T00:01:00+00:00')])))
  self.assertTrue(c.source_ready(dict(sourceObservers=[dict(copy_enabled=True,history_healthy=True,last_heartbeat_at='1970-01-01T00:03:19+00:00')])))

class FreshEnrollmentStartTests(LifecycleTests):
 def test_new_client_start_wakes_original_owner_publisher_before_claim(self):
  self.owned_aliases=[];called=[]
  def command(args,**kwargs):
   called.append(args);self.owned_aliases=['first']
  self.c.command=command;self.c._process=lambda job:called.append('claim-after-binding')
  with patch.dict(os.environ,EA_BOT_AUTHORIZATION_MODE='authenticated'):
   self.c.process(self.job)
   self.assertEqual(called,[['systemctl','start','ea-engine-enrollment.service','--no-block']])
   self.c.process(self.job)
   self.assertEqual(called[-1],'claim-after-binding')
 def test_missing_owner_does_not_block_other_starts_or_repeat_wake(self):
  calls=[];processed=[]
  self.c.aliases=lambda owner:[] if owner==self.job['owner_id'] else ['second']
  self.c.command=lambda args,**kwargs:calls.append(args)
  self.c._process=lambda job:processed.append(job['id'])
  other=dict(self.job,id='other-job',owner_id=99)
  self.c.db=lambda action:[self.job,other]
  self.c.watch=lambda:None
  with patch.dict(os.environ,EA_BOT_AUTHORIZATION_MODE='authenticated'):
   self.c.cycle()
   self.c.process(self.job)
  self.assertEqual(len(calls),1)
  self.assertEqual(processed,['other-job'])
 def test_unverified_owner_keeps_start_unclaimed(self):
  self.owned_aliases=[];self.c.command=lambda *a,**k:None;self.c._process=lambda job:self.fail('Cannot claim unverified owner')
  with patch.dict(os.environ,EA_BOT_AUTHORIZATION_MODE='authenticated'):self.c.process(self.job)

if __name__=='__main__':unittest.main()
