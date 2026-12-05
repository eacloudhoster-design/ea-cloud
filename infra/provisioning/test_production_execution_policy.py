import importlib.util,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'vps-mt5-service'))
from demo_worker import DemoAccount
spec=importlib.util.spec_from_file_location('production_policy',Path(__file__).with_name('production-execution-policy.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class ProductionPolicyTests(unittest.TestCase):
 def config(self,mode='demo'):
  return DemoAccount(broker='exness',login=987654321,server='Fixture',terminal_path=r'C:\fixture\terminal64.exe',journal_path='fixture.db',account_mode=mode)
 def owner(self):
  return dict(owner_id=42,mentor_id=17,owned=[dict(login='987654321',server='Fixture')],sources=[dict(login='654321',server='MasterFixture')],
   settings=dict(maxLotSize='.03',maxOpenTrades=6,maxDailyDrawdown='4',symbolFilters=[]),
   policy=dict(enabled=True,max_lot_size='.05',max_exposure_lots='.18',max_open_trades=8,max_daily_drawdown='6'))
 def test_real_settings_replace_acceptance_limits_without_changing_source_records(self):
  owner=self.owner();p=m.policy_from_owner(self.config(),owner,7200)
  self.assertEqual(p.max_volume,.03);self.assertEqual(p.max_open_trades,6);self.assertEqual(p.max_daily_drawdown,4);self.assertEqual(p.max_exposure_lots,.18)
  self.assertEqual(p.tenant_id,'client:42');self.assertEqual(len(p.allowed_sources),2);self.assertTrue(p.auto_symbol_mapping);self.assertEqual(owner['settings']['maxLotSize'],'.03')
 def test_original_ownership_and_separate_live_activation_required(self):
  owner=self.owner();owner['owned'][0]['login']='2'
  with self.assertRaisesRegex(ValueError,'OWNERSHIP'):m.policy_from_owner(self.config(),owner,0)
  with patch.dict(os.environ,{'EA_BOT_LIVE_EXECUTION_ENABLED':'0'}):
   with self.assertRaisesRegex(ValueError,'LIVE_PRODUCTION'):m.policy_from_owner(self.config('live'),self.owner(),0)
 def test_mentor_route_isolated_and_explicit_filters_preserved(self):
  a=self.owner();a['settings']['symbolFilters']=['EURUSD','XAUUSD'];p=m.policy_from_owner(self.config(),a,0)
  b=self.owner();b['mentor_id']=18;q=m.policy_from_owner(self.config(),b,0)
  self.assertEqual(len(set(p.allowed_sources)&set(q.allowed_sources)),1) # Same client's scanner scope only.
  self.assertTrue(all(v==['EURUSD','XAUUSD'] for v in p.allowed_sources.values()))
 def test_missing_source_or_invalid_risk_never_generates_permission(self):
  owner=self.owner();owner['sources']=[]
  with self.assertRaisesRegex(ValueError,'SOURCE'):m.policy_from_owner(self.config(),owner,0)
  owner=self.owner();owner['settings']['maxLotSize']='nan'
  with self.assertRaisesRegex(ValueError,'RISK'):m.policy_from_owner(self.config(),owner,0)
 def test_empty_saved_filter_matches_unset_without_weakening_other_limits(self):
  for value in [None,'','  \t ',[], '[]']:
   for scanner_only in [False,True]:
    owner=self.owner();owner['settings']['symbolFilters']=value
    policy=m.policy_from_owner(self.config(),owner,0,scanner_only=scanner_only)
    self.assertTrue(all(symbols==['*'] for symbols in policy.allowed_sources.values()))
    self.assertEqual(len(policy.allowed_sources),1 if scanner_only else 2)
    self.assertEqual(policy.max_volume,.03);self.assertEqual(policy.max_daily_drawdown,4)
 def test_explicit_invalid_filter_does_not_become_unrestricted(self):
  for value in ['not-json','{}','"EURUSD"','[null]', '[""]']:
   owner=self.owner();owner['settings']['symbolFilters']=value
   with self.assertRaises(ValueError):m.policy_from_owner(self.config(),owner,0)
