import importlib.util,unittest
from pathlib import Path
s=importlib.util.spec_from_file_location('audit',Path(__file__).resolve().parents[1]/'linux/verify-core-runtime.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class AuditTests(unittest.TestCase):
 def test_effective_dependencies_detect_the_real_dropin_regression(self):
  for alias in ['ss-newclient','ss-mentor','ss-anotherbroker']:
   good={'Requires':f'ea-selfservice-display@{alias}.service ea-selfservice-terminal@{alias}.service ea-execution-gates.service'}
   self.assertEqual(m.dynamic_dependency_errors(alias,good),[])
   bad={'Requires':good['Requires']+f' ea-account-display@{alias}.service ea-account-terminal@{alias}.service'}
   self.assertEqual(len(m.dynamic_dependency_errors(alias,bad)),2)
 def test_missing_gate_cannot_be_accepted_as_a_healthy_worker(self):
  self.assertTrue(any('EXECUTION_GATE_DEPENDENCY_MISSING' in e for e in m.dynamic_dependency_errors('ss-fixture',{'Requires':''})))

 def test_other_account_terminal_dependency_is_never_accepted(self):
  props={'Requires':'ea-selfservice-display@ss-own.service ea-selfservice-terminal@ss-own.service ea-execution-gates.service ea-selfservice-terminal@ss-other.service'}
  self.assertIn('FOREIGN_ACCOUNT_DEPENDENCY:ea-selfservice-terminal@ss-other.service',m.dynamic_dependency_errors('ss-own',props))

 def test_new_generated_accounts_do_not_require_a_manual_release_manifest_update(self):
  old={'/opt/ea-cloud/releases/reviewed/entry.py':'one','/etc/systemd/system/ea-engine-worker@ss-old.service':'old'}
  new={**old,'/etc/systemd/system/ea-engine-worker@ss-new.service':'new','/etc/systemd/system/ea-engine-worker@ss-new.service.d/20-dynamic-host.conf':'new'}
  self.assertEqual(m.reviewed_component_hashes(old),m.reviewed_component_hashes(new))
  new['/opt/ea-cloud/releases/reviewed/entry.py']='changed'
  self.assertNotEqual(m.reviewed_component_hashes(old),m.reviewed_component_hashes(new))
