"""Offline only: retain 0.01 cap; exercise partial logic with a synthetic finer-step contract."""
import sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_observer_sync import Broker
from observer_sync import ObserverSync,SyncJournal,synchronize
class DemoCapSimulation(unittest.TestCase):
 def run_target(self,broker,journal,target,revision,login=101):
  request=ObserverSync(mentorBotName='Fixture Mentor',login=login,password='SIMULATION-ONLY',server='SIMULATED',sourceKey='a'*64,revision=revision,symbol='SIMULATED_GOLD',target=target,sl=0,tp=0,maxVolume=.01,maxExposureLots=.02,maxOpenTrades=2,maxDailyDrawdown=1)
  return synchronize(broker,request,journal,lambda *a:None,broker.send)
 def test_partial_then_full_close_and_replay_keep_001_cap(self):
  with tempfile.TemporaryDirectory() as d:
   journal=SyncJournal(Path(d)/'simulation.sqlite3');broker=Broker();broker.symbol_info=lambda _:NS(volume_step=.001,volume_min=.001,volume_max=10,point=.01)
   self.assertTrue(self.run_target(broker,journal,.01,1)['success'])
   self.assertTrue(self.run_target(broker,journal,.006,2)['success']);self.assertAlmostEqual(broker.positions[0].volume,.006)
   count=len(broker.sent);journal=SyncJournal(journal.path);self.assertTrue(self.run_target(broker,journal,.006,2)['success']);self.assertEqual(len(broker.sent),count)
   self.assertTrue(self.run_target(broker,journal,0,3)['success']);self.assertEqual(broker.positions,[])
   self.assertTrue(all(r['volume']<=.01 for r in broker.sent));self.assertAlmostEqual(broker.sent[1]['volume'],.004)
 def test_real_gold_granularity_holds_subminimum_partial_without_rounding_up(self):
  with tempfile.TemporaryDirectory() as d:
   journal=SyncJournal(Path(d)/'gold-step.sqlite3');broker=Broker()
   self.assertTrue(self.run_target(broker,journal,.01,1)['success']);count=len(broker.sent)
   self.assertFalse(self.run_target(broker,journal,.005,2)['success']);self.assertEqual(len(broker.sent),count);self.assertAlmostEqual(broker.positions[0].volume,.01)
   journal=SyncJournal(journal.path);self.assertFalse(self.run_target(broker,journal,.005,2)['success']);self.assertEqual(len(broker.sent),count)
   self.assertTrue(self.run_target(broker,journal,0,3)['success']);self.assertEqual(broker.positions,[])
 def test_two_accounts_have_independent_allocations_and_duplicate_guards(self):
  with tempfile.TemporaryDirectory() as d:
   journal=SyncJournal(Path(d)/'multi.sqlite3');first,second=Broker(),Broker()
   self.assertTrue(self.run_target(first,journal,.01,1,101)['success']);self.assertTrue(self.run_target(second,journal,.01,1,202)['success'])
   self.assertTrue(self.run_target(first,journal,0,2,101)['success']);self.assertEqual(first.positions,[]);self.assertAlmostEqual(second.positions[0].volume,.01)
   before=len(second.sent);self.assertTrue(self.run_target(second,SyncJournal(journal.path),.01,1,202)['success']);self.assertEqual(len(second.sent),before)
if __name__=='__main__':unittest.main()
