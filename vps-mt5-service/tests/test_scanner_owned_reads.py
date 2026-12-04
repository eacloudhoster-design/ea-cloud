import sys, tempfile, time, unittest
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from demo_worker import DemoAccount, AccountRiskPolicy, create_demo_app

class ScannerOwnedReads(unittest.TestCase):
 def test_quotes_and_checks_use_bound_account_without_financial_submission(self):
  with tempfile.TemporaryDirectory() as root:
   sent=[];checks=[]
   policy=AccountRiskPolicy(tenant_id='client:7',allowed_sources={'a'*64:['EURUSD.m']},symbol_map={'EURUSD':'EURUSD.m'},max_volume=.03,max_exposure_lots=.06,max_open_trades=4,max_daily_drawdown=3,quote_clock_offset_seconds=7200)
   cfg=DemoAccount(broker='justmarkets',login=7,server='Fixture',terminal_path=r'C:\fixture\terminal64.exe',journal_path=str(Path(root)/'journal.db'),enabled=True,execution_approved=True,risk_policy=policy)
   account=NS(login=7,server='Fixture',trade_mode=0,trade_allowed=True,trade_expert=True)
   terminal=NS(connected=True,path=r'C:\fixture',data_path=r'C:\fixture',trade_allowed=True,tradeapi_disabled=False)
   info=NS(digits=5,point=.00001,trade_tick_size=.00001,trade_stops_level=1,volume_min=.01,volume_max=10,volume_step=.01,volume_limit=10,trade_mode=4,order_mode=3,filling_mode=1)
   sdk=NS(initialize=lambda *a,**k:True,account_info=lambda:account,terminal_info=lambda:terminal,symbol_select=lambda *a:True,symbol_info=lambda *a:info,symbol_info_tick=lambda *a:NS(bid=1.1,ask=1.1001,time_msc=int(time.time()*1000)+7200000),positions_get=lambda **k:(),orders_get=lambda **k:(),order_send=lambda r:sent.append(r),scanner_order_check=lambda r:(checks.append(r) or NS(retcode=0)),ACCOUNT_TRADE_MODE_DEMO=0)
   with TestClient(create_demo_app(cfg,sdk,'private','f'*64,stop_checker=lambda:False)) as client:
    headers={'Authorization':'Bearer '+'f'*64};body=dict(login=7,server='Fixture',password='private',symbol='EURUSD')
    quote=client.post('/v1/scanner-quote',headers=headers,json=body)
    self.assertEqual(quote.status_code,200);self.assertEqual(quote.json()['quote']['symbol'],'EURUSD.m');self.assertLess(abs(quote.json()['quote']['timeMs']-time.time()*1000),2000)
    check=client.post('/v1/scanner-check-order',headers=headers,json={**body,'direction':'BUY','orderType':'MARKET','entry':1.1001,'stopLoss':1.09,'takeProfit':1.13,'volume':.01})
    self.assertEqual(check.status_code,200);self.assertTrue(check.json()['brokerChecked']);self.assertEqual(len(checks),1);self.assertEqual(sent,[])
    self.assertEqual(client.post('/v1/scanner-quote',headers=headers,json={**body,'login':8}).status_code,403)
    self.assertEqual(client.post('/v1/scanner-quote',headers=headers,json={**body,'symbol':'OTHER'}).status_code,403)
    self.assertEqual(client.post('/v1/scanner-quote',json=body).status_code,401)
    self.assertEqual(sent,[])
    original=sdk.symbol_info_tick
    for tick in [None,NS(bid=0.,ask=0.,time_msc=0),NS(bid=1.1,ask=1.1001,time_msc=int(time.time()*1000)+7200000-10000)]:
     sdk.symbol_info_tick=lambda *args,value=tick:value
     bad=client.post('/v1/scanner-quote',headers=headers,json=body)
     self.assertEqual(bad.status_code,409);self.assertEqual(bad.json()['code'],'MT5_QUOTES_UNAVAILABLE')
    sdk.symbol_info_tick=original
    self.assertEqual(client.post('/v1/scanner-quote',headers=headers,json=body).status_code,200)
    self.assertEqual(sent,[])
