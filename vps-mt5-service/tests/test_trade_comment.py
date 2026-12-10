import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trade_comment import trade_comment, valid_trade_comment

class TradeCommentTests(unittest.TestCase):
    def test_exact_format_and_distinct_mentors(self):
        self.assertEqual(trade_comment('Alpha Bot'), 'Alpha Bot | EA Cloud')
        self.assertEqual(trade_comment('Beta Bot'), 'Beta Bot | EA Cloud')
    def test_only_name_is_shortened(self):
        self.assertEqual(trade_comment('SMC BLUEPRINT EA V3', 22), 'SMC BLUEPRI | EA Cloud')
        value = trade_comment('金' * 30)
        self.assertLessEqual(len(value.encode()), 31)
        self.assertTrue(value.endswith('| EA Cloud'))
    def test_actual_pinned_sdk_limit_shortens_only_name(self):
        value=trade_comment('SMC BLUEPRINT EA V3+')
        self.assertEqual(value,'SMC BLUEPRINT EA V | EA Cloud')
        self.assertEqual(len(value.encode()),29)

    def test_missing_or_fabricated_format_rejected(self):
        for value in (None, '', ' ', 'Alpha\nBot', 'Alpha|Bot'):
            with self.assertRaises(ValueError): trade_comment(value)
        for value in ('EC:abc', 'Alpha | EA CLOUD', '| EA Cloud'):
            self.assertFalse(valid_trade_comment(value))
        self.assertTrue(valid_trade_comment('Alpha Bot | EA Cloud'))
        self.assertTrue(valid_trade_comment('Alpha Bot| EA Cloud'))
