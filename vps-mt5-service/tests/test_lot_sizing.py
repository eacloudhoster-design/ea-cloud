import sys,unittest
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from lot_sizing import size_lots
class SizingTests(unittest.TestCase):
 def setUp(self):
  self.sdk=NS(symbol_info=lambda _:NS(volume_min=.01,volume_step=.01,volume_max=100),account_info=lambda:NS(equity=1000,margin_free=500),symbol_info_tick=lambda _:NS(ask=1.101,bid=1.1),order_calc_profit=lambda *a:-1000,order_calc_margin=lambda *a:10)
 def calc(self,method,**kw):return size_lots(self.sdk,'EURUSD',0,method,max_lots=2,**kw)['lots']
 def test_supported_methods_and_round_down(self):
  self.assertEqual(self.calc('fixed',volume=.129),.12)
  self.assertEqual(self.calc('multiplier',volume=.1,multiplier=2),.2)
  self.assertEqual(self.calc('equity_ratio',volume=.1,source_equity=500),.2)
  self.assertEqual(self.calc('risk_percent',risk_percent=2,stop_loss=1.09,cost_per_lot=100),.01)
 def test_invalid_stop_missing_costs_and_dust_never_raise_risk(self):
  for kw in [dict(risk_percent=1,stop_loss=1.2,cost_per_lot=100),dict(risk_percent=1,stop_loss=1.09),dict(risk_percent=.1,stop_loss=1.09,cost_per_lot=100)]:
   with self.assertRaises(ValueError):self.calc('risk_percent',**kw)
 def test_margin_missing_valuation_and_nonfinite_rejected(self):
  self.sdk.order_calc_margin=lambda *a:501
  with self.assertRaises(ValueError):self.calc('fixed',volume=.1)
  self.sdk.order_calc_margin=lambda *a:None
  with self.assertRaises(ValueError):self.calc('fixed',volume=.1)
  with self.assertRaises(ValueError):self.calc('fixed',volume=float('nan'))
