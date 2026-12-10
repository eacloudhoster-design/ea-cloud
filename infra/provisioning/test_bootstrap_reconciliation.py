import importlib.util,json,unittest
from pathlib import Path
from unittest.mock import patch
import test_worker_creation as fixture
spec=importlib.util.spec_from_file_location('recovery',Path(__file__).with_name('reconcile-bootstrap-enrollment.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tests(unittest.TestCase):
 def setUp(self):
  self.f=fixture.Tests();self.f.setUp();self.f.host.fail=True
  with self.assertRaises(RuntimeError):self.f.driver.create(self.f.request)
  self.f.host.fail=False;self.f.driver.cleanup(self.f.request['requestId']);self.home=self.f.root/'newhome';(self.home/'wine').mkdir();(self.home/'wine/original').write_text('retained fixture')
  self.record={k:self.f.request[k] for k in ['requestId','ownerKind','ownerId','login','server','broker','accountMode','executionEnabled']};self.calls=[]
  def helper(action,**fields):self.calls.append(action);return self.record if action.startswith('inspect') else {'connected':True,'executionEnabled':False}
  self.helper=helper;self.recovery=m.Recovery(self.f.driver,helper)
  self.space=patch.object(m.shutil,'disk_usage',return_value=type('Space',(),{'free':5*1024**3})());self.space.start()
 def tearDown(self):self.space.stop();self.f.tearDown()
 def test_readonly_reconciliation_retains_original_prefix_and_binding(self):
  r=self.recovery.run(self.record['requestId']);self.assertEqual(r['orders_submitted'],0);self.assertFalse(r['executionEnabled']);self.assertTrue(list(self.home.glob('wine.incomplete-*/original')))
  d=json.loads((self.f.state/'ss-fixture-enrollment.json').read_text());self.assertEqual(d['owner'],['client',7]);self.assertEqual(self.calls[-1],'finalize-readonly-enrollment')
  with self.assertRaises(ValueError):self.recovery.run(self.record['requestId'])
 def test_prepared_runtime_is_reused_without_replacing_prefix(self):
  (self.home/'.runtime-prepared').write_text('prepared')
  self.recovery.reviewed_prepared=True
  result=self.recovery.run(self.record['requestId']);self.assertEqual(result['orders_submitted'],0)
  self.assertTrue((self.home/'wine/original').is_file());self.assertFalse(list(self.home.glob('wine.incomplete-*')))
 def test_auto_mode_uses_actual_broker_mode_and_persists_it(self):
  self.record['accountMode']='auto';cfg=json.loads(self.f.host.encrypted['account.json']);cfg['account_mode']='auto';self.f.host.encrypted['account.json']=json.dumps(cfg)
  self.assertEqual(self.recovery.run(self.record['requestId'])['state'],'connected')
  self.assertEqual(json.loads(self.f.host.encrypted['account.json'])['account_mode'],'demo')
 def test_wrong_owner_never_restarts(self):
  self.record['ownerId']=99
  with self.assertRaises(ValueError):self.recovery.run(self.record['requestId'])
  self.assertTrue((self.home/'wine/original').exists())
 def test_previously_prepared_runtime_is_not_replayed(self):
  (self.home/'.runtime-prepared').touch()
  with self.assertRaises(ValueError):self.recovery.run(self.record['requestId'])
 def test_existing_descriptor_is_not_replayed(self):
  (self.f.state/'ss-fixture-enrollment.json').write_text('{}')
  with self.assertRaises(ValueError):self.recovery.run(self.record['requestId'])
 def test_missing_stop_holds(self):
  self.f.stops[0].unlink()
  with self.assertRaises(RuntimeError):self.recovery.run(self.record['requestId'])
 def test_binding_failure_stops_and_retains_state(self):
  def helper(action,**kw):
   if action.startswith('finalize'):raise ValueError('owner changed')
   return self.record
  with self.assertRaises(ValueError):m.Recovery(self.f.driver,helper).run(self.record['requestId'])
  self.assertFalse(self.f.host.live)
 def test_insufficient_storage_does_not_modify_original_prefix(self):
  with patch.object(m.shutil,'disk_usage',return_value=type('Space',(),{'free':1})()):
   with self.assertRaises(ValueError):self.recovery.run(self.record['requestId'])
  self.assertTrue((self.home/'wine/original').exists())
if __name__=='__main__':unittest.main()
