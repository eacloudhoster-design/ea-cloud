"""Explicit offline broker fixture; the implementation dispatches the official SDK."""
import sys,tempfile,unittest,sqlite3
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from observer_sync import SyncJournal,ObserverSync,synchronize
from pending_sync import PendingSync,synchronize_pending
class Broker:
 POSITION_TYPE_BUY=0
 def __init__(self):self.orders=[];self.positions=[];self.history={};self.sent=[];self.fail=False;self.next=100
 def account_info(self):return NS(equity=1000,margin_mode=2)
 def symbol_select(self,*args):return True
 def symbol_info(self,s):return NS(volume_step=.01,volume_min=.01,volume_max=10,point=.00001)
 def orders_get(self,**kw):return tuple(self.orders)
 def positions_get(self,**kw):return tuple(self.positions)
 def history_orders_get(self,ticket):return (self.history[ticket],) if ticket in self.history else ()
 def send(self,r,s):
  self.sent.append(dict(r))
  if self.fail:return None
  if r['action']==5:
   self.next+=1;o=NS(ticket=self.next,magic=r['magic'],symbol=s,type=r['type'],volume_current=r['volume'],price_open=r['price'],sl=r['sl'],tp=r['tp'],price_stoplimit=r['stoplimit'],type_time=r['type_time'],time_expiration=r['expiration']);self.orders.append(o)
  elif r['action']==7:
   o=next(x for x in self.orders if x.ticket==r['order'])
   for k,v in [('price_open',r['price']),('sl',r['sl']),('tp',r['tp']),('price_stoplimit',r['stoplimit']),('type_time',r['type_time']),('time_expiration',r['expiration'])]:setattr(o,k,v)
  else:
   o=next(x for x in self.orders if x.ticket==r['order']);self.orders.remove(o);self.history[o.ticket]=NS(**vars(o),state=2)
  return NS(retcode=10008 if r['action']==5 else 10009,order=o.ticket,deal=0,volume=0,price=0)
class PendingTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.j=SyncJournal(Path(self.tmp.name)/'state.sqlite3');self.b=Broker()
 def p(self,**kw):
  d=dict(mentorBotName='Fixture Mentor',login=1,server='Fixture',password='private',sourceKey='a'*64,revision=1,symbol='EURUSD',target=.1,sl=1.05,tp=1.2,maxVolume=1,maxExposureLots=2,maxOpenTrades=10,orderType=2,price=1.1);d.update(kw);return PendingSync(**d)
 def run_sync(self,**kw):return synchronize_pending(self.b,self.p(**kw),self.j,lambda *a:None,self.b.send)
 def test_all_six_pending_types_create_modify_cancel_and_deduplicate(self):
  for kind in range(2,8):
   source=f'{kind:064x}';extra={'stoplimit':1.08} if kind in (6,7) else {}
   self.assertTrue(self.run_sync(sourceKey=source,orderType=kind,**extra)['success'])
   self.assertTrue(self.run_sync(sourceKey=source,orderType=kind,**extra)['success'])
   self.assertTrue(self.run_sync(sourceKey=source,orderType=kind,revision=2,price=1.09,**extra)['success'])
   self.assertTrue(self.run_sync(sourceKey=source,orderType=kind,revision=3,state='cancel',**extra)['success'])
  self.assertEqual(len(self.b.sent),18);self.assertEqual(self.b.orders,[])
 def test_timeout_persists_hold_across_restart_and_revision(self):
  self.b.fail=True;self.assertTrue(self.run_sync()['uncertain']);self.b.fail=False
  self.j=SyncJournal(self.j.path);self.assertTrue(self.run_sync(revision=2)['uncertain']);self.assertEqual(len(self.b.sent),1)
 def test_external_fill_is_never_recreated_and_market_target_sees_active_pending(self):
  self.assertTrue(self.run_sync()['success']);o=self.b.orders.pop();self.b.history[o.ticket]=NS(**vars(o),state=4)
  self.assertEqual(self.run_sync(revision=2)['data']['pending_state'],'triggered')
  self.assertEqual(self.run_sync(revision=3)['data']['pending_state'],'triggered');self.assertEqual(len(self.b.sent),1)
 def test_active_pending_blocks_duplicate_market_open(self):
  self.assertTrue(self.run_sync()['success']);p=ObserverSync(**self.p().model_dump())
  r=synchronize(self.b,p,self.j,lambda *a:None,lambda *a:self.fail('Duplicate market order'))
  self.assertTrue(r['retriable']);self.assertFalse(r['submission_started'])
 def test_stale_conflicting_symbol_and_unsafe_volume_replacement_rejected(self):
  self.assertTrue(self.run_sync(revision=2)['success'])
  for kw in [dict(revision=1),dict(revision=2,price=1.09),dict(revision=3,symbol='GBPUSD')]:self.assertFalse(self.run_sync(**kw)['success'])
  self.assertEqual(len(self.b.sent),1)
 def test_missing_history_after_disappearance_holds_without_recreation(self):
  self.run_sync();self.b.orders.clear();self.assertTrue(self.run_sync(revision=2)['uncertain']);self.assertEqual(len(self.b.sent),1)
 def test_gross_exposure_counts_pending_and_positions(self):
  self.run_sync();self.assertFalse(self.run_sync(sourceKey='b'*64,maxExposureLots=.15)['success']);self.assertEqual(len(self.b.sent),1)
 def test_confirmed_cancel_can_be_followed_by_explicit_new_revision(self):
  self.run_sync();self.assertTrue(self.run_sync(revision=2,state='cancel')['success']);self.assertTrue(self.run_sync(revision=3)['success']);self.assertEqual(len(self.b.orders),1)
 def test_pending_magic_collision_is_rejected(self):
  self.run_sync();db=self.j.open();db.execute("UPDATE pending_allocations SET source=?",['f'*64]);db.commit();db.close()
  self.assertFalse(self.run_sync(revision=2)['success'])

 def test_type_and_volume_resize_confirm_cancel_before_new_placement(self):
  self.run_sync();result=self.run_sync(revision=2,target=.2,orderType=4)
  self.assertTrue(result['success']);self.assertEqual([r['action'] for r in self.b.sent],[5,8,5]);self.assertEqual(self.b.orders[0].volume_current,.2)
 def test_filled_pending_is_adopted_by_position_target_without_duplicate_open(self):
  self.run_sync();o=self.b.orders.pop();self.b.history[o.ticket]=NS(**vars(o),state=4)
  self.b.positions=[NS(ticket=201,magic=o.magic,type=0,volume=.1,sl=1.05,tp=1.2,symbol='EURUSD')]
  self.assertTrue(self.run_sync(revision=2,state='cancel')['success'])
  market=ObserverSync(**{**self.p().model_dump(),'sourceKey':'b'*64,'predecessorKey':'a'*64,'revision':3})
  r=synchronize(self.b,market,self.j,lambda *a:None,lambda *a:self.fail('Duplicate market opening'))
  self.assertTrue(r['success']);self.assertEqual(len(self.b.sent),1)
  self.b.positions=[];market.revision=4
  self.assertFalse(synchronize(self.b,market,self.j,lambda *a:None,lambda *a:self.fail('Reopening stopped position'))['success'])

 def test_expiration_uses_approved_broker_wall_clock(self):
  import time
  expiration=int(time.time()+3600)
  r=synchronize_pending(self.b,self.p(typeTime=2,expiration=expiration),self.j,lambda *a:None,self.b.send,broker_clock_offset=7200)
  self.assertFalse(r['success']);self.assertEqual(self.b.sent,[])
