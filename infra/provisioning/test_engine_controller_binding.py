import importlib.util,sys,unittest
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'vps-mt5-service'))
spec=importlib.util.spec_from_file_location('engine_control_binding',Path(__file__).with_name('engine-controller.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class OwnershipBindingTests(unittest.TestCase):
 def test_fresh_original_assignment_accepts_demo_live_and_legacy_unknown_metadata(self):
  for mode in ['demo','live']:
   config=NS(login=1,server='Fixture',role='client',broker='xm',account_mode=mode)
   row=dict(login=1,server='Fixture',owner_kind='client',owner_id=7,role='client',broker='xm',mode=mode)
   self.assertTrue(m.owned_assignment([row],config,'client',7));self.assertTrue(m.owned_assignment([{**row,'broker':None,'mode':None}],config,'client',7))
 def test_wrong_owner_role_account_broker_and_explicit_mode_never_adopted(self):
  config=NS(login=1,server='Fixture',role='client',broker='xm',account_mode='demo');row=dict(login=1,server='Fixture',owner_kind='client',owner_id=7,role='client',broker='xm',mode='demo')
  for key,value in [('owner_id',8),('owner_kind','mentor'),('role','mentor'),('login',2),('server','Other'),('broker','exness'),('mode','live')]:self.assertFalse(m.owned_assignment([{**row,key:value}],config,'client',7))
  self.assertFalse(m.owned_assignment([],config,'client',7))
