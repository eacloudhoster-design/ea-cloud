import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from follower_permissions_ui import wait_for_bound_window,select_options_page
class ReadinessTests(unittest.TestCase):
 def test_missing_or_unauthenticated_window_waits_for_exact_bound_login(self):
  states=iter([None,None,('bound-window','pid','process')]);sleeps=[];self.assertEqual(wait_for_bound_window(lambda:next(states),sleeps.append),('bound-window','pid','process'));self.assertEqual(sleeps,[.25,.25])
 def test_never_uses_wrong_process_or_ambiguous_window(self):
  def wrong():raise ValueError('Path mismatch')
  with self.assertRaises(ValueError):wait_for_bound_window(wrong,lambda _:self.fail('Wrong path must fail immediately'))
 def test_timeout_applies_no_permissions(self):
  with self.assertRaises(ValueError):wait_for_bound_window(lambda:None,lambda _:None,attempts=3)

class OptionsNavigationTests(unittest.TestCase):
 def test_fresh_profile_selects_actual_expert_tab_without_keyboard_guessing(self):
  state={'page':0};calls=[]
  def focus(tab,index):calls.append((tab,index));state['page']=index
  result=select_options_page(lambda:('bound-options','expert-controls') if state['page']==3 else None,lambda:['bound-options'],lambda dialog:['bound-tab'],lambda tab:11,focus,lambda _:None)
  self.assertEqual(result,('bound-options','expert-controls'));self.assertEqual(calls,[('bound-tab',i) for i in range(4)])
 def test_existing_expert_page_is_reused_without_changing_tabs(self):
  self.assertEqual(select_options_page(lambda:'verified-expert-controls',lambda:self.fail('Do not navigate a healthy page'),None,None,None),'verified-expert-controls')
 def test_ambiguous_or_invalid_tab_controls_cannot_receive_permission_changes(self):
  self.assertIsNone(select_options_page(lambda:None,lambda:['bound'],lambda _:['one','two'],lambda _:11,lambda *a:self.fail('Ambiguous dialog'),lambda _:None))
  with self.assertRaises(ValueError):select_options_page(lambda:None,lambda:['bound'],lambda _:['tab'],lambda _:0,lambda *a:self.fail('Invalid inventory'),lambda _:None)
