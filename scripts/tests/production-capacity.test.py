import importlib.util,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,ROOT/path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
capacity=load('capacity','infra/linux/production-capacity.py');activation=load('activation','infra/linux/prepare-production-activation.py')
class ProductionPlanning(unittest.TestCase):
 def test_preserves_headroom_and_counts_masters_and_followers(self):
  e=capacity.estimate(16,10);self.assertEqual(e['planning_account_envelope'],10);self.assertEqual(e['required_ram_gib'],16);self.assertTrue(e['not_a_software_limit']);self.assertFalse(e['broker_throughput_certified'])
 def test_new_accounts_include_disk_and_preserved_existing_data(self):
  self.assertGreater(capacity.estimate(32,22)['required_disk_gib'],capacity.estimate(16,10)['required_disk_gib'])
 def test_normal_profile_has_no_demo_deadline_or_hardcoded_accounts(self):
  demo=activation.profile();live=activation.profile(True);self.assertEqual(demo['EA_BOT_LIVE_EXECUTION_ENABLED'],'0');self.assertEqual(live['EA_BOT_LIVE_EXECUTION_ENABLED'],'1');self.assertEqual(live['EA_BOT_AUTHORIZATION_MODE'],'authenticated');self.assertFalse(any('DEADLINE' in k or 'LOT' in k or 'SYMBOL' in k for k in live))
if __name__=='__main__':unittest.main()
