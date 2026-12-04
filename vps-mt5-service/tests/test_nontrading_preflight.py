import sys,unittest
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from nontrading_preflight import preflight
class PreflightTests(unittest.TestCase):
 def setUp(self):
  self.checks=[];self.cfg={'login':1,'server':'Fixture','account_mode':'demo','terminal_path':r'C:\fixture\terminal64.exe'}
  self.sdk=NS(initialize=lambda *a,**k:True,shutdown=lambda:None,account_info=lambda:NS(login=1,server='Fixture',trade_mode=0),terminal_info=lambda:NS(connected=True,trade_allowed=False,path=r'C:\fixture',data_path=r'C:\fixture'),positions_get=lambda:(),orders_get=lambda:(),symbols_get=lambda:[NS(name='EURUSD',trade_mode=4,visible=True)],symbol_select=lambda *a:True,symbol_info=lambda _:NS(point=.00001,trade_tick_size=.00001,trade_stops_level=10,trade_freeze_level=0,volume_min=.01,order_mode=127,expiration_mode=15),symbol_info_tick=lambda _:NS(ask=1.101,bid=1.1,time_msc=100000),order_check=lambda r:self.checks.append(r) or NS(retcode=0),order_send=lambda *a:self.fail('A preflight must never call order_send'))
 def test_all_pending_formats_are_checked_without_any_order_dispatch(self):
  result=preflight(self.sdk,self.cfg,'SECRET_ONLY');self.assertTrue(result['success']);self.assertEqual(len(self.checks),6);self.assertTrue(result['orders_unchanged']);self.assertTrue(result['positions_unchanged']);self.assertNotIn('SECRET_ONLY',str(result));self.assertTrue(all(r['type_filling']==2 for r in self.checks))
 def test_trading_permission_identity_or_live_without_read_approval_blocks_preflight(self):
  self.sdk.terminal_info=lambda:NS(connected=True,trade_allowed=True,path=r'C:\fixture',data_path=r'C:\fixture')
  self.assertFalse(preflight(self.sdk,self.cfg,'SECRET')['success']);self.assertEqual(self.checks,[])
  self.cfg['account_mode']='live';self.assertFalse(preflight(self.sdk,self.cfg,'SECRET')['success']);self.assertEqual(self.checks,[])
