import unittest,hashlib,hmac,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from demo_worker import DemoAccount
from session_authority import approved_demo_waiver_seconds,make_grant
from real_mt5_adapter import assignment_digest,verify_session_grant
class WaiverTests(unittest.TestCase):
 def setUp(self):
  self.cfg=DemoAccount(broker='justmarkets',login=123,server='SyntheticDemo',terminal_path=r'C:\fixture\terminal64.exe',journal_path='synthetic.db',enabled=True,execution_approved=True);self.key=b'k'*32;self.gateway='a'*32;self.owner={'owner_kind':'client','owner_id':7,'mode':'demo'}
 def frame(self,**updates):
  m={'protocol':'ea-bot-execution-approval-v1','account_mode':'demo','owner_id':7,'confirmed':True,'demo_daily_drawdown_waiver':True,'assignment_digest':assignment_digest(self.cfg.model_copy(update={'enabled':False,'execution_approved':False}),self.gateway),'issued_at':100,'expires_at':3700};m.update(updates);mac=hmac.new(self.key,b'ea-bot-execution-approval\0'+json.dumps(m,sort_keys=True,separators=(',',':'),allow_nan=False).encode(),hashlib.sha256).hexdigest();return {'message':m,'mac':mac}
 def test_waiver_lifetime_cannot_outlive_signed_owner_window(self):
  seconds=approved_demo_waiver_seconds(self.cfg,self.gateway,self.key,self.owner,self.frame(),3600,now=200);self.assertEqual(seconds,3500)
  raw=make_grant(self.cfg,self.gateway,self.key,'connect-execute-demo',seconds,now=200000,demo_daily_drawdown_waiver=True);grant=verify_session_grant(raw,self.key,self.cfg,self.gateway,200000);self.assertTrue(grant.demo_daily_drawdown_waiver);self.assertEqual(grant.expires_ms,3700000)
 def test_missing_consent_wrong_owner_expired_and_live_frames_are_rejected(self):
  for changes in [{'demo_daily_drawdown_waiver':False},{'owner_id':8},{'expires_at':199},{'account_mode':'live'}]:
   with self.assertRaises(ValueError):approved_demo_waiver_seconds(self.cfg,self.gateway,self.key,self.owner,self.frame(**changes),3600,now=200)
  f=self.frame();f['message']['confirmed']=False
  with self.assertRaises(ValueError):approved_demo_waiver_seconds(self.cfg,self.gateway,self.key,self.owner,f,3600,now=200)
