import importlib.util,unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('inventory',Path(__file__).with_name('engine-inventory.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ProductionInventoryTests(unittest.TestCase):
 def base(self):return dict(services={},accounts=[],engine_enrollments=[],both_emergency_stops_active=False,active_execution_grant=False)
 def test_idle_normal_production_requires_no_grant(self):
  self.assertEqual(m.assess(self.base()),[])
 def test_another_tenant_grant_cannot_cover_unverified_worker(self):
  r=self.base();r['active_execution_grant']=True
  r['engine_enrollments']=[dict(alias='a',state='owned_session',service_state='active',grant_verified=True,journal_holds=0),dict(alias='b',state='owned_session',service_state='active',grant_verified=False,journal_holds=0)]
  self.assertEqual(m.assess(r),['b: active execution worker has no verified grant'])
 def test_stale_stop_publisher_still_alarms_when_idle(self):
  r=self.base();r['publisher']=dict(installed=True,metadata_fresh=False)
  self.assertEqual(m.assess(r),['Root stop publisher metadata unavailable or stale'])
if __name__=='__main__':unittest.main()
