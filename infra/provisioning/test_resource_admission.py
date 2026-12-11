import importlib.util,unittest,io
from unittest.mock import patch
from pathlib import Path
spec=importlib.util.spec_from_file_location('resources',Path(__file__).with_name('resource-admission.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class AdmissionTests(unittest.TestCase):
 def test_capacity_not_account_count(self):
  r=m.evaluate(10*m.GIB,3*m.GIB,m.GIB,2,.2)
  self.assertTrue(r['admit_new_account']);self.assertIsNone(r['account_count_limit'])
 def test_actual_idle_capacity_is_not_rejected_by_lagging_load_average(self):
  r=m.evaluate(10*m.GIB,3*m.GIB,m.GIB,2,8,cpu_idle_fraction=.75)
  self.assertTrue(r['admit_new_account']);self.assertEqual(r['load_one'],8)
 def test_actual_cpu_exhaustion_is_held_even_before_load_average_catches_up(self):
  r=m.evaluate(10*m.GIB,3*m.GIB,m.GIB,2,.1,cpu_idle_fraction=.1)
  self.assertEqual(r['reasons'],['CPU_CAPACITY_BUSY'])
 def test_untrusted_cpu_measurement_fails_closed(self):
  for value in [float('nan'),float('inf'),-1,1.5,'idle']:
   with self.assertRaises(ValueError):m.evaluate(10*m.GIB,3*m.GIB,m.GIB,2,.1,cpu_idle_fraction=value)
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
 def test_full_capacity_keeps_claims_queued_but_allows_nonfinancial_reconciliation(self):
  spec=importlib.util.spec_from_file_location('consumer',Path(__file__).with_name('provisioning-intent-consumer.py'));consumer=importlib.util.module_from_spec(spec);spec.loader.exec_module(consumer)
  calls=[]
  class Bridge:
   def call(self,action,**kwargs):calls.append(action);return {'reconciled':0}
  with patch.object(consumer,'resource_preflight',lambda:False),patch.object(consumer,'refresh_master'),patch.dict(consumer.os.environ,{'EA_ISOLATED_READONLY_PROVISIONING':'1'}),patch('sys.stdout',new_callable=io.StringIO):
   consumer.cycle(Path('/fixture/helper'),Bridge())
  self.assertEqual(calls,['reconcile-provisioning','defer-provisioning-capacity'])
 def test_persistent_bridge_reuses_one_child_and_does_not_replay(self):
  import tempfile,json,subprocess
  spec=importlib.util.spec_from_file_location('bridge_consumer',Path(__file__).with_name('provisioning-intent-consumer.py'));c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
  with tempfile.TemporaryDirectory() as tmp:
   helper=Path(tmp)/'helper.mjs';helper.write_text("import {createInterface} from 'node:readline';let n=0;for await(const line of createInterface({input:process.stdin})){const value=JSON.parse(line);console.log(JSON.stringify({action:value.action,n:++n}));}")
   bridge=c.HostBridge(helper,True)
   try:
    first=bridge.call('reconcile-provisioning');pid=bridge.process.pid;second=bridge.call('refresh-master-verification')
    self.assertEqual(first['n'],1);self.assertEqual(second['n'],2);self.assertEqual(bridge.process.pid,pid)
   finally:bridge.close()
if __name__=='__main__':unittest.main()
