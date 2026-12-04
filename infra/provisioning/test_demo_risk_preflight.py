import importlib.util,pathlib,unittest,sqlite3,tempfile
p=pathlib.Path(__file__).parents[1]/'linux/demo-risk-preflight.py';s=importlib.util.spec_from_file_location('risk',p);r=importlib.util.module_from_spec(s);s.loader.exec_module(r)
class DailyRiskPreflightTests(unittest.TestCase):
 def test_actual_recorded_demo_loss_is_held_without_baseline_reset(self):
  value=r.daily_entry_risk(4816.29,4722.29,1);self.assertFalse(value['passed']);self.assertAlmostEqual(value['drawdown_percent'],1.9517097184762546);self.assertFalse(value['baseline_changed'])
 def test_threshold_is_inclusive_and_matches_execution_guard(self):
  self.assertFalse(r.daily_entry_risk(1000,990,1)['passed']);self.assertTrue(r.daily_entry_risk(1000,990.01,1)['passed']);self.assertTrue(r.daily_entry_risk(1000,1010,1)['passed'])
 def test_invalid_numbers_never_advertise_eligibility(self):
  for a,b,c in [(0,1000,1),(1000,float('nan'),1),(1000,1000,0),(True,1000,1),(1000,False,1),(1000,1000,101)]:self.assertFalse(r.daily_entry_risk(a,b,c)['passed'])
 def test_new_day_can_be_prepared_without_deleting_previous_day(self):
  with tempfile.TemporaryDirectory() as folder:
   with sqlite3.connect(folder+'/synthetic.db') as db:
    db.execute('CREATE TABLE daily_risk(day TEXT,equity REAL)');db.execute("INSERT INTO daily_risk VALUES('2026-12-03',4816.29)");before=db.total_changes;row=db.execute("SELECT equity FROM daily_risk WHERE day='2026-12-04'").fetchone();value=r.daily_entry_risk(row[0] if row else None,4722.29,1);self.assertTrue(value['passed']);self.assertFalse(value['baseline_changed']);self.assertEqual(before,db.total_changes);self.assertEqual(db.execute('SELECT count(*) FROM daily_risk').fetchone()[0],1)
