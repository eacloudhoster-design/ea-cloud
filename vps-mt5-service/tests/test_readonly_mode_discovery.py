import sys,unittest
from pathlib import Path
from types import SimpleNamespace as N
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from demo_readonly_probe import probe
class SDK:
 ACCOUNT_TRADE_MODE_DEMO=0;ACCOUNT_TRADE_MODE_REAL=2;__version__='fixture'
 def __init__(self,mode):self.mode=mode
 def initialize(self,*a,**kw):return True
 def shutdown(self):pass
 def account_info(self):return N(login=123,server='ExactServer',trade_mode=self.mode,currency='USD',balance=1000,equity=1000)
 def terminal_info(self):return N(path=r'Z:\fixture',data_path=r'Z:\fixture',connected=True,trade_allowed=False)
 def positions_get(self):return ()
 def orders_get(self):return ()
 def symbols_get(self):return ()
class Tests(unittest.TestCase):
 def check_mode(self,mode,allow=True,expected='auto'):
  return probe(SDK(mode),dict(account_mode=expected,allow_live_readonly=allow,login=123,server='ExactServer',terminal_path=r'Z:\fixture\terminal64.exe'),'fixture-only')
 def test_demo_discovered_without_financial_permission(self):
  r=self.check_mode(0,False);self.assertTrue(r['identity_verified']);self.assertEqual(r['account']['mode'],'demo');self.assertFalse(r['execution_enabled']);self.assertEqual(r['financial_trades'],0)
 def test_live_discovery_stays_readonly(self):
  r=self.check_mode(2);self.assertTrue(r['identity_verified']);self.assertEqual(r['account']['mode'],'live');self.assertFalse(r['execution_enabled'])
 def test_unapproved_live_rejected(self):self.assertFalse(self.check_mode(2,False)['identity_verified'])
 def test_contest_mode_rejected(self):self.assertFalse(self.check_mode(1)['identity_verified'])
 def test_declared_demo_cannot_be_live(self):self.assertFalse(self.check_mode(2,expected='demo')['identity_verified'])
 def test_exact_requested_contract_without_symbol_fallback(self):
  sdk=SDK(0);sdk.symbols_get=lambda:(N(name='EURUSD.m',trade_mode=4),N(name='XAUUSD.m',trade_mode=4))
  selected=[];sdk.symbol_select=lambda s,v:selected.append(s) or True
  sdk.symbol_info=lambda s:N();sdk.symbol_info_tick=lambda s:N(bid=2000,ask=2001,time_msc=1)
  cfg=dict(account_mode='demo',login=123,server='ExactServer',terminal_path=r'Z:\fixture\terminal64.exe')
  r=probe(sdk,cfg,'fixture-only',symbol='XAUUSD.m');self.assertEqual(r['contract']['symbol'],'XAUUSD.m');self.assertEqual(selected,['XAUUSD.m'])
  selected.clear();r=probe(sdk,cfg,'fixture-only',symbol='XAUUSD');self.assertIn('unavailable',r['error']);self.assertEqual(selected,[])
if __name__=='__main__':unittest.main()
