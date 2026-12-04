import importlib.util,unittest,io
from unittest.mock import patch
from pathlib import Path
spec=importlib.util.spec_from_file_location('resources',Path(__file__).with_name('resource-admission.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class AdmissionTests(unittest.TestCase):
 def test_capacity_not_account_count(self):
  r=m.evaluate(10*m.GIB,3*m.GIB,m.GIB,2,.2)
  self.assertTrue(r['admit_new_account']);self.assertIsNone(r['account_count_limit'])
 def test_preserves_management_memory(self):
  r=m.evaluate(10*m.GIB,m.GIB,m.GIB,2,.2)
  self.assertEqual(r['reasons'],['MEMORY_RESERVE_REQUIRED']);self.assertFalse(r['existing_accounts_affected'])
 def test_disk_and_cpu_hold_without_mutation(self):
  r=m.evaluate(m.GIB,3*m.GIB,m.GIB,2,3)
  self.assertEqual(r['reasons'],['DISK_RESERVE_REQUIRED','CPU_CAPACITY_BUSY'])
 def test_invalid_measurement_fails_closed(self):
  with self.assertRaises(ValueError):m.evaluate(float('nan'),3*m.GIB,m.GIB,2,.1)
 def test_first_boot_growth_cannot_consume_management_disk_reserve(self):
  r=m.evaluate(3*m.GIB,3*m.GIB,m.GIB//4,2,.1,growth_bytes=2*m.GIB)
  self.assertEqual(r['reasons'],['DISK_RESERVE_REQUIRED'])
  self.assertEqual(r['required_disk_bytes'],4*m.GIB+m.GIB//4)
 def test_consumer_does_not_claim_or_run_helper_when_full(self):
  spec=importlib.util.spec_from_file_location('consumer',Path(__file__).with_name('provisioning-intent-consumer.py'))
  consumer=importlib.util.module_from_spec(spec);spec.loader.exec_module(consumer)
  with patch.object(consumer,'resource_preflight',return_value=False),patch.object(consumer.os,'geteuid',return_value=0),patch.object(consumer.sys,'argv',['consumer','--helper','/opt/ea-cloud/releases/test/helper.mjs']),patch.object(consumer.Path,'is_file',return_value=True),patch.object(consumer.Path,'open',return_value=io.StringIO()),patch.object(consumer.fcntl,'flock'),patch.dict(consumer.os.environ,{'EA_ISOLATED_READONLY_PROVISIONING':'1'}),patch.object(consumer.subprocess,'run') as helper,patch('sys.stdout',new_callable=io.StringIO):
   consumer.main();helper.assert_not_called()
if __name__=='__main__':unittest.main()
