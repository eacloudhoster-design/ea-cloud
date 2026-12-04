import importlib.util,sys,unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('source_restore',Path(__file__).resolve().parents[2]/'infra/linux/source-webrequest-restore.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));from source_webrequest_ui import validate
class SourcePermissionTests(unittest.TestCase):
 def setUp(self):
  self.home=Path('/bound/source');self.cfg=dict(role='mentor',enabled=False,execution_approved=False,login=1,server='Fixture',broker='fixture',account_mode='demo',terminal_path=r'Z:\bound\source\terminal\terminal64.exe');self.owner=dict(owner_kind='mentor',role='mentor',owner_id=1,login=1,server='Fixture',broker='fixture',mode='demo',verified_at=1000)
 def test_exact_original_readonly_source_only(self):
  self.assertEqual(m.binding(self.cfg,self.owner,self.home,1001)['origin'],'https://eacloudhoster.online')
  for delta in [dict(role='client'),dict(enabled=True),dict(execution_approved=True),dict(login=2),dict(terminal_path=r'Z:\other\terminal64.exe')]:
   with self.assertRaises(ValueError):m.binding({**self.cfg,**delta},self.owner,self.home,1001)
  for delta in [dict(owner_kind='client'),dict(owner_id=None),dict(server='Other'),dict(verified_at=0)]:
   with self.assertRaises(ValueError):m.binding(self.cfg,{**self.owner,**delta},self.home,100000)
 def test_only_official_origin_and_no_extra_credentials(self):
  p=dict(origin='https://eacloudhoster.online',terminal_path=self.cfg['terminal_path'],login=1)
  self.assertEqual(validate(p),p)
  for delta in [dict(origin='https://example.invalid'),dict(password='forbidden'),dict(login=True)]:
   with self.assertRaises(ValueError):validate({**p,**delta})

class SourceUnitTests(unittest.TestCase):
 def test_only_owned_dynamic_mentor_gets_idempotent_normal_ui_poststart(self):
  import tempfile,json
  spec=importlib.util.spec_from_file_location('source_enroll',Path(__file__).resolve().parents[2]/'infra/provisioning/engine-enrollment.py');e=importlib.util.module_from_spec(spec);spec.loader.exec_module(e)
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp)/'accounts';unit=Path(temp)/'units';account=root/'ss-fixture';account.mkdir(parents=True);(account/'owner-binding.json').write_text(json.dumps(dict(owner_kind='mentor',role='mentor')));(account/'account.json').write_text(json.dumps(dict(role='mentor',enabled=False,execution_approved=False)))
   self.assertTrue(e.configure_source_permission('ss-fixture',root,unit));self.assertFalse(e.configure_source_permission('ss-fixture',root,unit));text=(unit/'ea-source-observer-url@.service').read_text();self.assertIn('source-owner.json',text);self.assertIn('NoNewPrivileges=yes',text);self.assertNotIn('AllowLiveTrading',text);self.assertIn('Wants=ea-source-observer-url@ss-fixture.service',next(unit.rglob('*.conf')).read_text())
   self.assertFalse(e.configure_source_permission('client-fixture',root,unit));(account/'account.json').write_text(json.dumps(dict(role='mentor',enabled=True,execution_approved=True)))
   with self.assertRaises(ValueError):e.configure_source_permission('ss-fixture',root,unit)
