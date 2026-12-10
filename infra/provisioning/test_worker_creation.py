import importlib.util,json,tempfile,unittest,uuid,hashlib
from pathlib import Path
spec=importlib.util.spec_from_file_location('driver',Path(__file__).with_name('dedicated-worker-driver.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Host:
 def __init__(self):self.calls=[];self.fail=False;self.live=False;self.bad=False;self.encrypted={}
 def verify_slot(self,s):self.calls.append('verify')
 def decrypt(self,n,p):return self.encrypted[n]
 def encrypt(self,n,v,p):self.encrypted[n]=v;p.write_bytes(b'ENCRYPTED_FIXTURE');p.chmod(0o600);self.calls.append('encrypt')
 def prepare(self,s):self.calls.append('prepare')
 def persist(self,s,enabled):self.calls.append('persist:'+str(enabled))
 def start(self,s,c):self.calls.append('start');self.live=True
 def snapshot(self,s,t):
  if self.fail:raise TimeoutError('SECRET_VENDOR_ERROR')
  return dict.fromkeys(('success','read_only','initialized','identity_verified','portable_paths_verified','connected','positions_read_verified','orders_read_verified'),True)|{'automated_trading_enabled':False,'execution_enabled':False,'financial_trades':0,'account':{'login':999 if self.bad else 123,'server':'FixtureDemo','mode':'demo'}}
 def stop(self,s):self.calls.append('stop');self.live=False
 def inactive(self,s):return not self.live
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.image=self.root/'clean-image';self.image.mkdir()
  for name in ('python/python.exe','terminal/terminal64.exe'):
   p=self.image/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('offline fixture')
  self.state=self.root/'state';self.state.mkdir(mode=0o700)
  self.stops=[self.root/'STOP',self.root/'CLEANUP'];[p.touch() for p in self.stops]
  slot={'id':'ss-fixture','broker':'justmarkets','servers':['FixtureDemo'],'uid':40001,'gid':40001,'port':10080,'display':200,'home':str(self.root/'newhome'),'image':str(self.image),'manifest':{str(p.relative_to(self.image)):m.sha(p) for p in self.image.rglob('*') if p.is_file()}}
  self.config={'enabled':True,'state_root':str(self.state),'stops':list(map(str,self.stops)),'slots':[slot]};self.host=Host();self.driver=m.Driver(self.config,self.host)
  self.request={'requestId':str(uuid.uuid4()),'ownerKind':'client','ownerId':7,'broker':'justmarkets','login':'123','server':'FixtureDemo','password':'PASSWORD_FIXTURE_ONLY','role':'client','accountMode':'demo','executionEnabled':False}
 def test_unseeded_dynamic_image_is_rejected_before_host_allocation(self):
  slot=self.config['slots'][0];self.config['slots']=[];self.config['dynamic_images']={'justmarkets':{'image':str(self.image),'manifest':slot['manifest']}}
  self.host.allocate_slot=lambda *args:self.fail('An unseeded profile must never allocate an OS identity')
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  with self.driver.db() as db:self.assertEqual(db.execute('SELECT count(*) FROM allocations').fetchone()[0],0)
 def test_auto_mode_is_resolved_from_broker_proof_and_persisted(self):
  self.config['allow_live_readonly']=True;self.request['accountMode']='auto'
  self.driver.create(self.request)
  descriptor=json.loads((self.state/'ss-fixture-enrollment.json').read_text());self.assertEqual(descriptor['accountMode'],'demo')
  self.assertEqual(json.loads(self.host.encrypted['account.json'])['account_mode'],'demo');self.assertFalse(descriptor['executionEnabled'])
 def test_auto_mode_rejects_unrecognized_broker_mode(self):
  self.config['allow_live_readonly']=True;self.request['accountMode']='auto';old=self.host.snapshot
  self.host.snapshot=lambda *args:old(*args)|{'account':{'login':123,'server':'FixtureDemo','mode':'contest'}}
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  self.assertFalse(self.host.live)
 def tearDown(self):self.tmp.cleanup()
 def test_create_separate_home_encrypted_creds_verified_descriptor(self):
  result=self.driver.create(self.request);self.assertEqual(result['state'],'verified_readonly');self.assertTrue((self.root/'newhome').is_dir());self.assertEqual((self.root/'newhome').stat().st_mode&0o777,0o700)
  for p in self.state.rglob('*'):
   if p.is_file():self.assertNotIn(b'PASSWORD_FIXTURE_ONLY',p.read_bytes())
  cfg=json.loads((self.state/'ss-fixture-enrollment.json').read_text());self.assertEqual(cfg['owner'],['client',7]);self.assertFalse(cfg['executionEnabled']);self.assertIn('persist:True',self.host.calls)
 def test_duplicate_request_never_restarts(self):
  self.driver.create(self.request)
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  self.assertEqual(self.host.calls.count('start'),1)
 def test_reconciliation_requires_host_absence_and_fences_old_request(self):
  self.config['accounts_root']=str(self.root)
  self.driver.static_registry=lambda:[]
  self.host.inactive_alias=lambda alias:not self.host.live
  r=self.request
  verify=lambda:self.driver.verify_no_allocation(r['requestId'],r['login'],r['server'])
  with self.assertRaises(FileNotFoundError):verify()
  self.driver.db().close()
  self.host.live=True
  with self.assertRaises(RuntimeError):verify()
  self.host.live=False
  artifact=self.state/('ss-'+hashlib.sha256(m.canonical([r['login'],r['server']]).encode()).hexdigest()[:18]+'-runtime.env')
  artifact.touch()
  with self.assertRaises(RuntimeError):verify()
  artifact.unlink()
  verify();verify()
  with self.assertRaises(RuntimeError):self.driver.create(r)
  self.driver.create(r|{'requestId':str(uuid.uuid4())})
  with self.assertRaises(RuntimeError):verify()
  self.assertEqual(self.host.calls.count('start'),1)
 def test_cross_owner_same_account_blocked(self):
  self.driver.create(self.request);self.request.update(requestId=str(uuid.uuid4()),ownerId=99)
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  self.assertEqual(self.host.calls.count('start'),1)
 def test_ini_injection_password_refused_before_reservation(self):
  self.request['password']='password\n[Experts]\nEnabled=1'
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  self.assertNotIn('start',self.host.calls)
 def test_unknown_broker_role_live_and_command_refused(self):
  for k,v in [('broker','unknown'),('role','mentor'),('accountMode','live'),('executionEnabled',True),('command','shell')]:
   with self.subTest(k=k),self.assertRaises(RuntimeError):self.driver.create(self.request|{k:v})
  self.assertNotIn('start',self.host.calls)
 def test_image_extra_file_and_tampering_fail_closed(self):
  (self.image/'unexpected').write_text('no')
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  (self.image/'unexpected').unlink();(self.image/'python/python.exe').write_text('modified')
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
 def test_symlink_image_refused(self):
  (self.image/'link').symlink_to('/etc/passwd')
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
 def test_stops_mandatory_and_default_disabled(self):
  self.config['enabled']=False
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  self.config['enabled']=True;self.stops[1].unlink()
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
 def test_opt_in_isolated_readonly_admission_does_not_require_stopping_unrelated_accounts(self):
  self.config['isolated_readonly_provisioning']=True
  self.stops[0].unlink();self.stops[1].unlink()
  result=self.driver.create(self.request)
  self.assertEqual(result['state'],'verified_readonly');self.assertFalse(result['executionEnabled'])
  bound=json.loads(self.host.encrypted['account.json'])
  self.assertFalse(bound['enabled']);self.assertFalse(bound['execution_approved'])
 def test_wrong_broker_identity_holds_and_stops(self):
  self.host.bad=True
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  self.assertFalse(self.host.live);self.assertIn('stop',self.host.calls)
 def test_partial_creation_timeout_not_retried(self):
  self.host.fail=True
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  self.assertEqual(self.host.calls.count('start'),1)
 def test_cleanup_requires_stop_confirmation_preserves_evidence(self):
  self.driver.create(self.request);result=self.driver.cleanup(self.request['requestId']);self.assertFalse(result['resourcesDeleted']);self.assertFalse(self.host.live);self.assertTrue((self.root/'newhome').exists())
 def test_broker_server_must_be_in_reviewed_slot_admission(self):
  self.request['server']='AnotherBrokerServer'
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  self.assertNotIn('start',self.host.calls)
 def test_existing_static_account_cannot_create_a_second_worker(self):
  from types import SimpleNamespace
  from unittest.mock import patch
  original_stat=m.Path.lstat;original_read=m.Path.read_text
  self.config['existing_registry']='/etc/ea-cloud/readonly-relay/registry.json'
  def metadata(path,*a,**kw):return SimpleNamespace(st_mode=m.stat.S_IFREG|0o600,st_uid=0) if str(path)==self.config['existing_registry'] else original_stat(path,*a,**kw)
  def contents(path,*a,**kw):return json.dumps({'accounts':[{'login':123,'server':'FixtureDemo'}]}) if str(path)==self.config['existing_registry'] else original_read(path,*a,**kw)
  with patch.object(m.Path,'lstat',metadata),patch.object(m.Path,'read_text',contents),self.assertRaises(RuntimeError):self.driver.create(self.request)
  self.assertNotIn('start',self.host.calls)
 def test_legacy_count_cap_does_not_block_independent_available_slot(self):
  self.config['max_active_workers']=1
  with self.driver.db() as db:db.execute("INSERT INTO allocations VALUES('old','prior','[\"client\",7]','ss-prior','held')")
  self.assertEqual(self.driver.create(self.request)['state'],'verified_readonly')
 def test_capacity_and_existing_home_refused(self):
  self.config['slots']=[]
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
 def test_stop_after_materialization_prevents_start(self):
  old=self.host.prepare
  def prepare(s):old(s);self.stops[0].unlink()
  self.host.prepare=prepare
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  self.assertNotIn('start',self.host.calls)
 def test_approved_live_readonly_uses_exact_live_identity_and_never_execution(self):
  self.request['accountMode']='live'
  with self.assertRaises(RuntimeError):self.driver.create(self.request)
  self.config['allow_live_readonly']=True
  snapshot=self.host.snapshot
  def live(s,t):
   proof=snapshot(s,t);proof['account']['mode']='live';return proof
  self.host.snapshot=live
  self.assertEqual(self.driver.create(self.request)['state'],'verified_readonly')
  descriptor=json.loads((self.state/'ss-fixture-enrollment.json').read_text());self.assertEqual(descriptor['accountMode'],'live');self.assertFalse(descriptor['executionEnabled'])
 def test_explicit_reverification_never_reallocates_or_restarts(self):
  self.driver.create(self.request);self.driver.cleanup(self.request['requestId']);self.host.live=True
  before=self.host.calls.count('start');self.assertEqual(self.driver.verify_retained(self.request['requestId'])['state'],'verified_readonly');self.assertEqual(self.host.calls.count('start'),before)
  with self.driver.db() as db:self.assertEqual(db.execute('SELECT state FROM allocations').fetchone()[0],'verified_readonly')
 def test_reverification_wrong_identity_stops_and_holds(self):
  self.driver.create(self.request);self.driver.cleanup(self.request['requestId']);self.host.live=True;self.host.bad=True
  with self.assertRaises(RuntimeError):self.driver.verify_retained(self.request['requestId'])
  self.assertFalse(self.host.live)
  with self.driver.db() as db:self.assertEqual(db.execute('SELECT state FROM allocations').fetchone()[0],'held')
 def test_reverification_does_not_accept_active_or_unknown_allocations(self):
  self.driver.create(self.request);before=self.host.calls.count('start')
  with self.assertRaises(RuntimeError):self.driver.verify_retained(self.request['requestId'])
  with self.assertRaises(RuntimeError):self.driver.verify_retained(str(uuid.uuid4()))
  self.assertEqual(self.host.calls.count('start'),before)
 def test_sdk_failure_retains_allowlisted_diagnostic_without_sensitive_body(self):
  import urllib.request,urllib.error,io
  from unittest.mock import patch,MagicMock
  error=urllib.error.HTTPError('http://fixture',503,'unavailable',{},io.BytesIO(b'{"sdk_error_code":-10005,"initialized":false,"password":"SENSITIVE_FIXTURE","error":"SENSITIVE_FIXTURE"}'))
  response=MagicMock();response.status=200;response.read.return_value=b'{"success":true}';response.__enter__.return_value=response
  opener=MagicMock();opener.open.side_effect=[error,response]
  with patch.object(urllib.request,'build_opener',return_value=opener),patch.object(m.time,'sleep'):
   m.SystemdHost(self.config).snapshot(self.config['slots'][0],'FIXTURE')
  text=(self.state/'ss-fixture-startup.ndjson').read_text();self.assertNotIn('SENSITIVE_FIXTURE',text);self.assertEqual(json.loads(text)['sdk_error_code'],-10005)
 def test_readonly_startup_waits_for_api_without_restarting_worker(self):
  import urllib.request
  from unittest.mock import patch,MagicMock
  response=MagicMock();response.status=200;response.read.return_value=b'{"success":true}';response.__enter__.return_value=response
  opener=MagicMock();opener.open.side_effect=[OSError('not ready'),response]
  with patch.object(urllib.request,'build_opener',return_value=opener),patch.object(m.time,'sleep'):
   result=m.SystemdHost(self.config).snapshot(self.config['slots'][0],'FIXTURE')
  self.assertTrue(result['success']);self.assertEqual(opener.open.call_count,2);self.assertNotIn('start',self.host.calls)
 def test_isolated_readonly_snapshot_does_not_depend_on_global_acceptance_stops(self):
  import urllib.request
  from unittest.mock import patch,MagicMock
  self.config['isolated_readonly_provisioning']=True
  for p in self.stops:p.unlink()
  response=MagicMock();response.status=200;response.read.return_value=json.dumps(self.host.snapshot({},'fixture')).encode();response.__enter__.return_value=response
  opener=MagicMock();opener.open.return_value=response
  with patch.object(urllib.request,'build_opener',return_value=opener):
   proof=m.SystemdHost(self.config).snapshot(self.config['slots'][0],'fixture')
  self.assertTrue(proof['read_only']);self.assertEqual(proof['financial_trades'],0)
  self.config['isolated_readonly_provisioning']=False
  with patch.object(urllib.request,'build_opener',return_value=opener),self.assertRaises(RuntimeError):m.SystemdHost(self.config).snapshot(self.config['slots'][0],'fixture')
 def test_safe_failure_codes_require_no_committed_allocation(self):
  self.assertEqual(m.creation_failure_exit(self.driver,self.request['requestId'],RuntimeError('RESOURCE_CAPACITY_HELD: DISK_RESERVE_REQUIRED')),75)
  self.assertEqual(m.creation_failure_exit(self.driver,self.request['requestId'],RuntimeError('ACCOUNT_ALREADY_BOUND')),73)
  self.assertEqual(m.creation_failure_exit(self.driver,self.request['requestId'],RuntimeError('setup')),78)
  self.driver.create(self.request)
  for error in ['RESOURCE_CAPACITY_HELD: DISK_RESERVE_REQUIRED','ACCOUNT_ALREADY_BOUND','setup']:
   self.assertEqual(m.creation_failure_exit(self.driver,self.request['requestId'],RuntimeError(error)),70)
if __name__=='__main__':unittest.main(verbosity=2)
