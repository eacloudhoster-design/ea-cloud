import unittest,sys,json,hmac,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from demo_worker import DemoAccount,AccountRiskPolicy
from real_mt5_adapter import assignment_digest
from session_authority import make_grant
from terminal_permission_authority import permission_packet
class PermissionAuthorityTests(unittest.TestCase):
 def setUp(self):
  self.key=b'k'*32;self.gateway='a'*32;self.cfg=DemoAccount(broker='deriv',login=1,server='Fixture',terminal_path=r'Z:\fixture\terminal64.exe',journal_path='fixture.db',enabled=True,execution_approved=True,risk_policy=AccountRiskPolicy(tenant_id='client:7',allowed_sources={'a'*64:['EURUSD']},max_volume=1,max_exposure_lots=2,max_open_trades=2,max_daily_drawdown=1))
  self.owner=dict(owner_kind='client',role='client',owner_id=7,login=1,server='Fixture',broker='deriv',mode='demo');self.frame=make_grant(self.cfg,self.gateway,self.key,'connect-execute-demo',120,now=1000000)
  message=dict(protocol='ea-bot-execution-approval-v1',confirmed=True,owner_id=7,assignment_digest=assignment_digest(self.cfg.model_copy(update={'enabled':False,'execution_approved':False}),self.gateway),issued_at=990,expires_at=1120,account_mode='demo');self.approval={'message':message,'mac':hmac.new(self.key,b'ea-bot-execution-approval\0'+json.dumps(message,sort_keys=True,separators=(',',':')).encode(),hashlib.sha256).hexdigest()}
 def test_valid_signed_owner_scoped_window_only(self):
  p=permission_packet(self.cfg,self.owner,self.frame,self.key,self.gateway,self.approval,1000);self.assertEqual(p['login'],1);self.assertNotIn('password',p)
  for owner in [{**self.owner,'owner_id':8},{**self.owner,'owner_kind':'mentor'},{**self.owner,'server':'Other'}]:
   with self.assertRaises(ValueError):permission_packet(self.cfg,owner,self.frame,self.key,self.gateway,self.approval,1000)
 def test_expiry_unsigned_and_readonly_grants_cannot_enable_terminal(self):
  for frame,approval,now in [(self.frame,{**self.approval,'mac':'0'*64},1000),(self.frame,self.approval,1080),(make_grant(self.cfg,self.gateway,self.key,'connect-read',120,now=1000000),self.approval,1000)]:
   with self.assertRaises(Exception):permission_packet(self.cfg,self.owner,frame,self.key,self.gateway,approval,now)
