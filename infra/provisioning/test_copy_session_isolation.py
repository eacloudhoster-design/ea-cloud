import unittest,importlib.util
from pathlib import Path
spec=importlib.util.spec_from_file_location('authority',Path(__file__).resolve().parents[1]/'linux/copy-session-authority.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class SessionIsolationTests(unittest.TestCase):
 def test_offline_or_revoked_peer_never_suppresses_another_owned_session(self):
  sessions=[dict(login=i,server='Fixture',owner_id=i) for i in range(1,5)]
  owners=[dict(s,owner_kind='client') for s in sessions[:3]]
  registry=[dict(s,enrollment_state='owned_session',alias='fixture'+str(s['login'])) for s in sessions]
  registry[2]['enrollment_state']='owner_suspended';calls=[]
  def prove(s,b):
   calls.append(s['login'])
   if s['login']==1:raise TimeoutError('SECRET_DIAGNOSTIC')
   return True
  self.assertEqual(m.eligible_sessions(sessions,owners,registry,prove),[sessions[1]]);self.assertEqual(calls,[1,2])

class DeadlineTests(unittest.TestCase):
 def test_delayed_proof_cannot_extend_original_authorization(self):
  self.assertEqual(m.bounded_copy_deadline(130,100,200,[250,210]),200)
  self.assertEqual(m.bounded_copy_deadline(130,100,200,[180,210]),180)
 def test_expiry_empty_unbounded_and_nonfinite_deadlines_refuse(self):
  for args in [(200,100,200,[250]),(100,3601,200,[250]),(100,100,200,[]),(100,100,float('nan'),[250])]:
   with self.assertRaises(ValueError):m.bounded_copy_deadline(*args)
