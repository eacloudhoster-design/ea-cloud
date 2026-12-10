"""New authenticated intent recovery; never replay, trade or take over another owner."""
import json,uuid,unittest
import test_worker_creation as fixture
class Tests(unittest.TestCase):
 def setUp(self):
  self.f=fixture.Tests();self.f.setUp();self.f.host.fail=True
  with self.assertRaises(RuntimeError):self.f.driver.create(self.f.request)
  self.f.host.fail=False;self.f.driver.cleanup(self.f.request['requestId']);self.home=self.f.root/'newhome';(self.home/'.runtime-prepared').write_text('prepared');self.old=self.f.request['requestId'];self.new={**self.f.request,'requestId':str(uuid.uuid4()),'password':'FRESH_OWNER_SECRET'}
 def tearDown(self):self.f.tearDown()
 def test_new_same_owner_intent_reuses_only_stopped_unverified_terminal(self):
  result=self.f.driver.create(self.new);self.assertEqual(result['state'],'verified_readonly');self.assertFalse(result['executionEnabled'])
  with self.f.driver.db() as db:
   self.assertIsNone(db.execute('SELECT 1 FROM allocations WHERE request=?',(self.old,)).fetchone());self.assertEqual(db.execute('SELECT state FROM allocations WHERE request=?',(self.new['requestId'],)).fetchone()[0],'verified_readonly')
   self.assertIsNotNone(db.execute("SELECT 1 FROM audit WHERE request=? AND event='fresh_owner_reauthentication_superseded'",(self.old,)).fetchone())
  self.assertTrue((self.f.state/(self.old+'.allocation-sealed.json')).exists());self.assertTrue((self.f.state/'ss-fixture-credential-history'/self.old).is_dir())
  descriptor=json.loads((self.f.state/'ss-fixture-enrollment.json').read_text());self.assertEqual(descriptor['owner'],['client',7]);self.assertEqual(descriptor['requestId'],self.new['requestId'])
  self.assertEqual(self.f.host.encrypted['broker-password'],'FRESH_OWNER_SECRET')
  with self.assertRaises(RuntimeError):self.f.driver.create(self.f.request)
  for p in self.f.state.rglob('*'):
   if p.is_file():self.assertNotIn(b'FRESH_OWNER_SECRET',p.read_bytes())
 def test_other_owner_cannot_touch_credentials_or_start(self):
  self.f.host.calls.clear()
  with self.assertRaises(RuntimeError):self.f.driver.create({**self.new,'ownerId':8})
  self.assertNotIn('start',self.f.host.calls);self.assertNotIn('encrypt',self.f.host.calls)
 def test_active_or_uncertain_account_cannot_restart(self):
  self.f.host.live=True
  with self.assertRaises(RuntimeError):self.f.driver.create(self.new)
  self.f.host.live=False
  with self.f.driver.db() as db:db.execute("UPDATE allocations SET state='held' WHERE request=?",(self.old,))
  with self.assertRaises(RuntimeError):self.f.driver.create(self.new)
 def test_broker_identity_failure_stops_and_retains_new_attempt(self):
  self.f.host.bad=True
  with self.assertRaises(RuntimeError):self.f.driver.create(self.new)
  self.assertFalse(self.f.host.live)
  with self.f.driver.db() as db:self.assertEqual(db.execute('SELECT state FROM allocations WHERE request=?',(self.new['requestId'],)).fetchone()[0],'stopped_retained')
  self.assertFalse((self.f.state/'ss-fixture-enrollment.json').exists())
 def test_verified_descriptor_always_prevents_recovery(self):
  (self.f.state/'ss-fixture-enrollment.json').write_text('{}')
  with self.assertRaises(RuntimeError):self.f.driver.create(self.new)
if __name__=='__main__':unittest.main()
