import sys,unittest
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pending_sync import PendingSync,synchronize_pending
from observer_sync import SyncJournal
import test_real_mt5_adapter as fixture
import test_pending_sync as pending_fixture
class AdapterTests(unittest.TestCase):
 def setUp(self):
  self.h=fixture.RealAdapterTests();self.h.setUp();self.addCleanup(self.h.tearDown);self.b=pending_fixture.Broker()
  self.h.sdk.orders_get=self.b.orders_get;self.h.sdk.history_orders_get=self.b.history_orders_get
  self.h.sdk.order_send=lambda r:self.b.send(r,r['symbol']);self.d=self.h.driver();self.h.own(self.d)
 def call(self,**changes):
  data=dict(mentorBotName='Fixture Mentor',login=123,server='FixtureDemo',password='ignored',sourceKey='a'*64,revision=1,symbol='EURUSD',target=.1,sl=1,tp=2,maxVolume=1,maxExposureLots=2,maxOpenTrades=10,orderType=2,price=1.1);data.update(changes);p=PendingSync(**data)
  def send(r,s):
   with self.d.execution_scope(lambda:not self.h.stop):return self.d.send(r,s)
  return synchronize_pending(self.d,p,SyncJournal(self.h.cfg.journal_path),lambda *a:self.h.connect(self.d) and None,send)
 def test_real_adapter_constructs_all_pending_types_modify_cancel(self):
  for kind in range(2,8):
   changes=dict(sourceKey=f'{kind:064x}',orderType=kind,stoplimit=1.08 if kind in (6,7) else 0)
   self.assertTrue(self.call(**changes)['success']);self.assertEqual(self.b.sent[-1]['type_filling'],2)
   self.assertTrue(self.call(**changes,revision=2,price=1.09)['success'])
   self.assertTrue(self.call(**changes,revision=3,state='cancel')['success'])
  self.assertEqual(len(self.b.sent),18)
 def test_stop_during_preflight_prevents_pending_submission_and_holds(self):
  def check(r):self.h.stop=True;return NS(retcode=0)
  self.h.sdk.order_check=check
  self.assertTrue(self.call()['uncertain']);self.assertEqual(self.b.sent,[]);self.assertTrue(self.d.held)
 def test_foreign_pending_ticket_cannot_be_modified_or_removed(self):
  self.call();self.b.orders[0].magic=7
  self.assertTrue(self.call(revision=2)['uncertain']);self.assertEqual(len(self.b.sent),1)
 def test_expiration_contract_and_volume_checked_before_sdk_send(self):
  info=self.h.sdk.symbol_info('EURUSD');info.expiration_mode=1;self.h.sdk.symbol_info=lambda _:info
  self.assertTrue(self.call(typeTime=2,expiration=2147480000)['uncertain']);self.assertEqual(self.b.sent,[])
 def test_placed_receipt_without_broker_order_is_held_and_never_replayed(self):
  self.h.sdk.order_send=lambda r:NS(retcode=10008,order=999,deal=0,volume=0,price=0)
  self.assertTrue(self.call()['uncertain']);self.assertTrue(self.call(revision=2)['uncertain'])
