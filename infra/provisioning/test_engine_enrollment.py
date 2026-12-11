import importlib.util,tempfile,unittest,json,time,sqlite3
from pathlib import Path
from types import SimpleNamespace as NS
spec=importlib.util.spec_from_file_location('enrollment',Path(__file__).with_name('engine-enrollment.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class EnrollmentTests(unittest.TestCase):
 def test_bounded_handover_waits_for_background_mutation_lease(self):
  import threading,fcntl
  with self.assertRaises(BlockingIOError):m.Enrollments(self.e.root,self.e.state,lock_timeout=.02)
  release=threading.Timer(.15,lambda:fcntl.flock(self.e.lease,fcntl.LOCK_UN));release.start()
  started=time.monotonic()
  try:
   other=m.Enrollments(self.e.root,self.e.state,lock_timeout=1)
   try:self.assertGreaterEqual(time.monotonic()-started,.1)
   finally:other.close()
  finally:release.join()
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.base=Path(self.tmp.name);self.e=m.Enrollments(self.base/'private',self.base/'state');self.addCleanup(lambda:self.e.close())
 def add(self,alias='first',login=1,role='client'):
  home=self.base/alias;home.mkdir(exist_ok=True)
  cfg=dict(broker='deriv',login=login,server='Fixture',role=role,terminal_path='Z:'+str(home/'terminal/terminal64.exe').replace('/','\\'),journal_path='Z:'+str(home/'state.db').replace('/','\\'))
  def enc(name,value,path):path.write_bytes(b'ENCRYPTED_FIXTURE');path.chmod(0o600)
  return self.e.add_existing(alias,cfg,'SECRET_FIXTURE',home=home,encryptor=enc,user_lookup=lambda _:NS(pw_dir=str(home),pw_uid=123))
 def test_enrollment_persistent_idempotent_and_default_standby(self):
  first=self.add();self.assertEqual(self.add(),first)
  cfg=json.loads((self.e.root/'first/account.json').read_text());self.assertFalse(cfg['enabled']);self.assertFalse(cfg['execution_approved'])
  for p in self.base.rglob('*'):
   if p.is_file():self.assertNotIn(b'SECRET_FIXTURE',p.read_bytes())
  self.e.close();self.e=m.Enrollments(self.base/'private',self.base/'state');self.assertEqual(self.add(),first)
 def test_owner_cannot_be_invented_reassigned_or_bound_from_stale_proof(self):
  self.add();proof=dict(login=1,server='Fixture',broker='deriv',role='client',mode='demo',owner_kind='client',owner_id=7,verified_at=time.time(),owner_approved=True)
  self.e.bind_verified_owner(proof)
  for changes in [dict(owner_id=8),dict(verified_at=time.time()-61),dict(owner_approved=False),dict(role='mentor')]:
   with self.assertRaises(ValueError):self.e.bind_verified_owner(proof|changes)
  self.assertEqual(self.e.db.execute('SELECT owner_id FROM accounts').fetchone()[0],7)
 def test_multiple_accounts_and_roles_keep_separate_ports_journals_and_secrets(self):
  ports={self.add('a'+str(i),i+1,'mentor' if i%3==0 else 'client') for i in range(12)};self.assertEqual(len(ports),12)
  rows=self.e.bindings(lambda alias:json.loads((self.e.root/alias/'account.json').read_text()));self.assertEqual(len(rows),12);self.assertTrue(all(r['standby'] and 'owner_kind' not in r for r in rows))
 def test_duplicate_physical_account_cannot_have_two_homes(self):
  self.add()
  with self.assertRaises(ValueError):self.add('another',1)

 def test_broker_outage_preserves_owner_but_real_revocation_stops_only_affected_account(self):
  self.add();proof=dict(login=1,server='Fixture',broker='deriv',role='client',mode='demo',owner_kind='client',owner_id=7,verified_at=time.time(),owner_approved=True);self.e.bind_verified_owner(proof)
  row=self.e.db.execute('SELECT * FROM accounts').fetchone();approved={row['identity']:('client',7,'deriv','client','demo')};stops=[]
  self.assertEqual(m.reconcile_revocations(self.e,approved,stops.append),[]);self.assertEqual(stops,[])
  self.assertEqual(self.e.db.execute('SELECT state FROM accounts').fetchone()[0],'owned_standby')
  self.assertEqual(m.reconcile_revocations(self.e,{row['identity']:('client',7,None,'client',None)},stops.append),[])
  approved[row['identity']]=('client',8,'deriv','client','demo')
  self.assertEqual(m.reconcile_revocations(self.e,approved,stops.append),['first']);self.assertEqual(stops,['first'])
  self.assertEqual(self.e.db.execute('SELECT state FROM accounts').fetchone()[0],'owner_suspended')

 def test_revocation_is_committed_before_shutdown_and_retried_without_resuming(self):
  self.add();self.e.bind_verified_owner(dict(login=1,server='Fixture',broker='deriv',role='client',mode='demo',owner_kind='client',owner_id=7,verified_at=time.time(),owner_approved=True))
  order=[]
  def publish():order.append('deny');self.assertEqual(self.e.db.execute('SELECT state FROM accounts').fetchone()[0],'owner_suspended')
  def failed_stop(alias):order.append('stop');raise TimeoutError('SECRET_NOT_LOGGED')
  self.assertEqual(m.reconcile_revocations(self.e,{},failed_stop,publish),['first']);self.assertEqual(order,['deny','stop'])
  stops=[];m.reconcile_revocations(self.e,{},stops.append,publish);self.assertEqual(stops,['first'])

class DormantTemplateTests(unittest.TestCase):
 def test_only_owned_standby_accounts_need_resident_processes(self):
  self.assertFalse(m.needs_standby_process(dict(standby=True)))
  self.assertFalse(m.needs_standby_process(dict(standby=False,owner_kind='client',owner_id=1)))
  for kind in ['client','mentor']:self.assertTrue(m.needs_standby_process(dict(standby=True,owner_kind=kind,owner_id=1)))
