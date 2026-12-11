import importlib.util,unittest,tempfile,os
from pathlib import Path
s=importlib.util.spec_from_file_location('enrollment_units',Path(__file__).with_name('engine-enrollment.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
TEMPLATE='[Unit]\nRequires=ea-account-display@%i.service ea-account-terminal@%i.service ea-execution-gates.service\nAfter=network-online.target ea-account-terminal@%i.service\nConflicts=ea-account-readonly@%i.service ea-engine-standby@%i.service\n[Service]\nUser=ea-account-%i\nLoadCredentialEncrypted=broker-password:/private/%i/password\nExecStart=/reviewed/supervisor\nNoNewPrivileges=yes\n'
class DynamicUnitsTests(unittest.TestCase):
 def test_complete_fragment_preserves_security_and_replaces_only_host_dependencies(self):
  text=m.dynamic_worker_fragment(TEMPLATE)
  for token in ['ea-selfservice-display@%i.service','ea-selfservice-terminal@%i.service','ea-selfservice-readonly@%i.service','ea-engine-standby@%i.service','ea-execution-gates.service','LoadCredentialEncrypted=broker-password:/private/%i/password','NoNewPrivileges=yes']:self.assertIn(token,text)
  for old in ['ea-account-display@','ea-account-terminal@','ea-account-readonly@']:self.assertNotIn(old,text)
 def test_generator_is_idempotent_for_every_dynamic_identity(self):
  if os.geteuid()!=0:self.skipTest('Root-owned unit fixture')
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'ea-engine-worker@.service').write_text(TEMPLATE)
   for alias in ['ss-mentor','ss-client','ss-live','ss-otherbroker']:
    home=Path('/var/lib/ea-cloud/selfservice-accounts')/alias
    self.assertTrue(m.configure_dynamic_units(alias,home,root));self.assertFalse(m.configure_dynamic_units(alias,home,root));self.assertNotIn('Requires=',(root/('ea-engine-worker@'+alias+'.service.d/20-dynamic-host.conf')).read_text())
 def test_noncanonical_home_and_custom_instance_are_preserved(self):
  with self.assertRaises(ValueError):m.configure_dynamic_units('ss-fixture',Path('/wrong'))
  if os.geteuid()!=0:return
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'ea-engine-worker@.service').write_text(TEMPLATE);instance=root/'ea-engine-worker@ss-fixture.service';instance.write_text('CUSTOM USER UNIT')
   with self.assertRaises(ValueError):m.configure_dynamic_units('ss-fixture',Path('/var/lib/ea-cloud/selfservice-accounts/ss-fixture'),root)
   self.assertEqual(instance.read_text(),'CUSTOM USER UNIT')
