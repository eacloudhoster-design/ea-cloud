import importlib.util,unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('startup',Path(__file__).resolve().parents[1]/'linux/supervise-portable-terminal.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class SourceStartupTests(unittest.TestCase):
 def test_owned_observer_overlay_preserves_password_and_forbids_financial_permissions(self):
  for encoding in ['utf-8','utf-16']:
   content='[Common]\nLogin=123\nServer=Fixture\nPassword=p$&=private\n[Experts]\nEnabled=0\nAllowLiveTrading=0\nAllowDllImport=0\n'
   value=dict(protocol='ea-cloud-source-startup-v1',login=123,server='Fixture',expert='EACloudMaster_'+'a'*16+'\\Observer',symbol=None)
   text=m.source_startup(content.encode(encoding),value).decode(encoding)
   self.assertIn('Password=p$&=private',text);self.assertIn('Enabled=0',text);self.assertNotIn('Enabled=1',text);self.assertIn('AllowLiveTrading=0',text);self.assertIn('AllowDllImport=0',text)
   self.assertEqual(text.count('[StartUp]'),1);self.assertNotIn('Symbol=',text)
   self.assertEqual(m.source_startup(text.encode(encoding),value).decode(encoding).count('[StartUp]'),1)
 def test_verified_chart_loads_with_global_trading_disabled(self):
  content=b'[Common]\nLogin=123\nServer=Fixture\n[Experts]\nEnabled=1\nAllowLiveTrading=1\nAllowDllImport=1\n'
  value=dict(protocol='ea-cloud-source-startup-v1',login=123,server='Fixture',expert='EACloudMaster_'+'a'*16+'\\Observer',symbol='EURUSD.fixture')
  text=m.source_startup(content,value).decode()
  self.assertIn('Symbol=EURUSD.fixture',text)
  for field in ['Enabled','AllowLiveTrading','AllowDllImport']:
   self.assertIn(field+'=0',text);self.assertNotIn(field+'=1',text)
 def test_different_account_and_expert_path_injection_are_refused(self):
  content=b'[Common]\nLogin=123\nServer=Fixture\nPassword=private\n'
  value=dict(protocol='ea-cloud-source-startup-v1',login=456,server='Fixture',expert='EACloudMaster_'+'a'*16+'\\Observer',symbol=None)
  with self.assertRaises(ValueError):m.source_startup(content,value)
  value.update(login=123,expert='..\\Other')
  with self.assertRaises(ValueError):m.source_startup(content,value)
