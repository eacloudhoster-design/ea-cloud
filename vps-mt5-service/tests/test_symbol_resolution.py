import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from symbol_resolution import resolve_symbol,allowed_symbol
class SymbolResolutionTests(unittest.TestCase):
 def test_exact_then_unambiguous_suffix_only(self):
  self.assertEqual(resolve_symbol('BTCUSD.m',['BTCUSD']),'BTCUSD')
  self.assertEqual(resolve_symbol('EURUSD',['EURUSDm']),'EURUSDm')
  self.assertEqual(resolve_symbol('BTCUSD',['BTCUSD','BTCUSD.m']),'BTCUSD')
  with self.assertRaisesRegex(ValueError,'AMBIGUOUS'):resolve_symbol('BTCUSD',['BTCUSD.m','BTCUSDc'])
  with self.assertRaisesRegex(ValueError,'UNAVAILABLE'):resolve_symbol('XAUUSD',['EURUSD'])
 def test_signed_filters_and_other_sources_stay_closed(self):
  self.assertTrue(allowed_symbol('XAUUSD.m',['XAUUSD']))
  self.assertTrue(allowed_symbol('EURUSD',['*']))
  self.assertFalse(allowed_symbol('EURUSD',[]));self.assertFalse(allowed_symbol('BTCUSD',['EURUSD']))
