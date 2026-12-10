"""Offline release completeness and systemd selector regression checks."""
import importlib.util,unittest
from pathlib import Path
s=importlib.util.spec_from_file_location('deploy',Path(__file__).with_name('deploy-enrollment-reconciliation.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class Tests(unittest.TestCase):
 def test_both_runtime_callers_ship_resource_admission(self):
  self.assertIn('infra/provisioning/resource-admission.py',m.FILES)
 def test_selectors_have_real_newlines_and_clear_previous_command(self):
  actual=m.service_override('/usr/bin/node /reviewed/private-service.cjs')
  self.assertEqual(actual.splitlines(),['[Service]','ExecStart=','ExecStart=/usr/bin/node /reviewed/private-service.cjs'])
  self.assertNotIn('\\n',actual)
  source=Path(m.__file__).read_text();self.assertEqual(source.count('service_override(f'),2)
 def test_migration_is_selected_by_name_not_file_position(self):
  source=Path(m.__file__).read_text();self.assertIn("release/'migrations/20261207_provisioning_reconciliation_checks.sql'",source)
if __name__=='__main__':unittest.main()
