import importlib.util,tempfile,unittest
from pathlib import Path
s=importlib.util.spec_from_file_location('inventory',Path(__file__).resolve().parents[1]/'linux/engine-inventory.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class InventoryCapacityTests(unittest.TestCase):
 def test_alerts_use_the_same_image_growth_and_reserves_as_the_provisioner(self):
  with tempfile.TemporaryDirectory() as tmp:
   image=Path(tmp);(image/'file').write_bytes(b'fixture');calls=[]
   class Resource:
    def snapshot(self,*args,**kwargs):calls.append((args,kwargs));return {'admit_new_account':False}
   config={'dynamic_images':{'anybroker':{'image':str(image)}},'wine_bootstrap_growth_bytes':3*1024**3}
   self.assertFalse(m.provisioning_capacity(Resource(),config)['admit_new_account']);self.assertEqual(calls,[(('/var/lib/ea-cloud',7,config),{'growth_bytes':3*1024**3})])
 def test_missing_profiles_fail_closed(self):
  with self.assertRaises(ValueError):m.provisioning_capacity(None,{})
