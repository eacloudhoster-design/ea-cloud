import importlib.util,json,pathlib,unittest
p=pathlib.Path(__file__).parents[1]/'linux/demo-acceptance-observer.py';spec=importlib.util.spec_from_file_location('observer',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ReceiptTests(unittest.TestCase):
 def test_only_actual_receipt_triggers_extra_readonly_snapshot(self):
  for msg in [m.RECEIPT,'[SignalWorker] claim and load timings','secret-not-a-valid-json']:
   row=json.dumps({'MESSAGE':json.dumps({'msg':msg})});self.assertEqual(m.receipt_line(row),msg==m.RECEIPT)
  for raw in ['bad','null','[]',json.dumps({'MESSAGE':'non-json'})]:self.assertFalse(m.receipt_line(raw))
