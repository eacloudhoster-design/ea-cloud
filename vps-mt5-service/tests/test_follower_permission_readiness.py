import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from follower_permissions_ui import wait_for_bound_window
class ReadinessTests(unittest.TestCase):
 def test_missing_or_unauthenticated_window_waits_for_exact_bound_login(self):
  states=iter([None,None,('bound-window','pid','process')]);sleeps=[];self.assertEqual(wait_for_bound_window(lambda:next(states),sleeps.append),('bound-window','pid','process'));self.assertEqual(sleeps,[.25,.25])
 def test_never_uses_wrong_process_or_ambiguous_window(self):
  def wrong():raise ValueError('Path mismatch')
  with self.assertRaises(ValueError):wait_for_bound_window(wrong,lambda _:self.fail('Wrong path must fail immediately'))
 def test_timeout_applies_no_permissions(self):
  with self.assertRaises(ValueError):wait_for_bound_window(lambda:None,lambda _:None,attempts=3)
