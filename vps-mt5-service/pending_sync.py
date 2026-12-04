"""Durable absolute pending-order targets; never retry an ambiguous submission.

All six MT5 pending order types use the same account lock, SDK authority and
emergency gates as position targets. A filled order is never recreated.
"""
import hashlib,json,math,secrets,time
from datetime import datetime,timezone
from typing import Literal
from pydantic import Field,model_validator
from observer_sync import ObserverSync,reply,order_comment
from trade_comment import trade_comment

class PendingSync(ObserverSync):
    orderType:Literal[2,3,4,5,6,7]
    state:Literal['active','cancel']='active'
    price:float=Field(gt=0)
    stoplimit:float=Field(default=0,ge=0)
    typeTime:Literal[0,1,2,3]=0
    expiration:int=Field(default=0,ge=0)
    @model_validator(mode='after')
    def valid_pending(self):
        if not all(math.isfinite(v) for v in (self.target,self.price,self.stoplimit,self.sl,self.tp,self.maxVolume)) or self.target<0:raise ValueError('Invalid pending target')
        if self.state=='active' and (self.target<=0 or (self.orderType in (6,7))!=(self.stoplimit>0)):raise ValueError('Pending volume/stop-limit required')
        if self.typeTime in (2,3) and self.expiration<=0:raise ValueError('Explicit expiration required')
        if self.typeTime in (0,1) and self.expiration!=0:raise ValueError('Expiration not supported by lifetime')
        return self

def schema(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS pending_allocations(scope TEXT PRIMARY KEY,account TEXT NOT NULL,source TEXT NOT NULL,magic INTEGER NOT NULL,symbol TEXT NOT NULL,revision INTEGER NOT NULL,request_hash TEXT NOT NULL,phase TEXT NOT NULL,ticket INTEGER,response TEXT,UNIQUE(account,magic));
    CREATE TABLE IF NOT EXISTS pending_intents(id TEXT PRIMARY KEY,scope TEXT NOT NULL,revision INTEGER NOT NULL,request TEXT NOT NULL,created_at REAL NOT NULL,phase TEXT NOT NULL,receipt TEXT);''')
    if 'routing_key' not in {r[1] for r in db.execute('PRAGMA table_info(pending_allocations)')}:db.execute('ALTER TABLE pending_allocations ADD COLUMN routing_key TEXT')
    db.commit()

def synchronize_pending(mt5,p,journal,connect,send,*,broker_clock_offset=0):
    try: trade_comment(p.mentorBotName)
    except ValueError as error: return reply(False,str(error),submission_started=False)
    account=json.dumps([p.login,p.server],separators=(',',':'))
    scope=hashlib.sha256((account+p.sourceKey).encode()).hexdigest()
    magic=(int(hashlib.sha256(p.sourceKey.encode()).hexdigest()[:8],16)&0x3fffffff)|0x40000000
    digest=hashlib.sha256(json.dumps(p.model_dump(mode='json',exclude={'password'}),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    db=journal.open();schema(db)
    try:
        old=db.execute('SELECT * FROM pending_allocations WHERE scope=?',[scope]).fetchone()
        if old:
            if old['symbol']!=p.symbol or old['routing_key']!=p.routingKey or p.revision<old['revision']:return reply(False,'Pending identity or revision conflict')
            if old['phase'] in ('dispatching','replacing','held'):return reply(False,'Pending submission requires history reconciliation',uncertain=True)
            if p.revision==old['revision']:
                if old['request_hash']!=digest:return reply(False,'Pending revision payload conflict')
                if old['response']:return json.loads(old['response'])
        if p.target>p.maxVolume:return reply(False,'Pending target exceeds configured volume')
        # A magic collision must be rejected across both position and pending namespaces.
        for table in ('allocations','pending_allocations'):
            collision=db.execute('SELECT source FROM '+table+' WHERE account=? AND magic=?',[account,magic]).fetchone()
            if collision and collision['source']!=p.sourceKey:return reply(False,'Source allocation collision')
        error=connect(p.login,p.password.get_secret_value(),p.server)
        if error is not None:return reply(False,'Pending account unavailable before submission',retriable=bool(getattr(error,'retriable',True)),submission_started=False)
        if not mt5.symbol_select(p.symbol,True):return reply(False,'Pending symbol unavailable')
        info=mt5.symbol_info(p.symbol);a=mt5.account_info()
        if info is None or a is None:return reply(False,'Broker pending contract unavailable')
        if old is None:
            db.execute("INSERT INTO pending_allocations(scope,account,source,magic,symbol,revision,request_hash,phase,ticket,response) VALUES(?,?,?,?,?,?,?,'planned',NULL,NULL)",[scope,account,p.sourceKey,magic,p.symbol,p.revision,digest])
            db.execute('UPDATE pending_allocations SET routing_key=? WHERE scope=?',[p.routingKey,scope])
        else:db.execute("UPDATE pending_allocations SET revision=?,request_hash=?,response=NULL WHERE scope=?",[p.revision,digest,scope])
        db.commit()
        def finish(ok,message,phase='done',**kw):
            result=reply(ok,message,**kw)
            db.execute('UPDATE pending_allocations SET phase=?,response=? WHERE scope=?',[phase,json.dumps(result),scope]);db.commit();return result
        def hold(message):return finish(False,message,'held',uncertain=True)
        def history(ticket):
            rows=mt5.history_orders_get(ticket=ticket)
            if rows is None:return None
            rows=[r for r in rows if int(r.ticket)==ticket and int(r.magic)==magic and r.symbol==p.symbol]
            return rows[0] if len(rows)==1 else None
        def submitted(request):
            op=secrets.token_hex(14);request.update(magic=magic,symbol=p.symbol,comment=trade_comment(p.mentorBotName))
            db.execute("INSERT INTO pending_intents VALUES(?,?,?,?,?,'dispatching',NULL)",[op,scope,p.revision,json.dumps(request,sort_keys=True),time.time()])
            db.execute("UPDATE pending_allocations SET phase='dispatching' WHERE scope=?",[scope]);db.commit()
            result=send(request,p.symbol)
            if result is None:return None
            receipt={k:getattr(result,k,0) for k in ('retcode','order','deal','volume','price')}
            db.execute("UPDATE pending_intents SET phase='acknowledged',receipt=? WHERE id=?",[json.dumps(receipt),op]);db.commit()
            if getattr(result,'reconciliation_required',False):return None
            return result
        orders=mt5.orders_get(symbol=p.symbol);positions=mt5.positions_get(symbol=p.symbol)
        if orders is None or positions is None:return finish(False,'Pending broker snapshot unavailable')
        owned=[r for r in orders if int(r.magic)==magic]
        if len(owned)>1:return hold('Multiple pending tickets for one source')
        ticket=old['ticket'] if old else None
        if ticket and owned and int(owned[0].ticket)!=ticket:
            # Stop-limit conversion can create another ticket; do not adopt it blindly.
            return hold('Pending ticket changed; reconcile conversion/history')
        if ticket and not owned:
            h=history(ticket)
            if h is None:return hold('Pending ticket disappeared; history unavailable')
            if int(h.state) in (3,4) or any(int(x.magic)==magic for x in positions):
                return finish(True,'Pending order triggered; no replacement submitted','triggered',data={'ticket':str(ticket),'pending_state':'triggered'})
            if int(h.state) not in (2,5,6):return hold('Pending ticket history is not conclusive')
            if old['phase'] not in ('cancelled','rejected','expired') and p.state=='active':
                return finish(False,'Pending order removed outside copier; explicit reconciliation required','external_removal')
        if old and old['phase'] in ('triggered','external_removal') and p.state=='active':return finish(False,'Pending lifecycle already ended; no recreation',old['phase'])
        if not owned and any(int(x.magic)==magic for x in positions):
            return finish(True,'Source already has a filled position; no pending order created','triggered',data={'pending_state':'triggered'})
        if p.state=='cancel':
            if not owned:return finish(True,'Pending source cancelled; no active ticket','cancelled',data={'pending_state':'cancelled'})
            r=submitted({'action':8,'order':int(owned[0].ticket)})
            if r is None:return hold('Pending cancellation outcome uncertain')
            if r.retcode!=10009:return hold('Pending cancellation was not confirmed')
            after=mt5.orders_get(symbol=p.symbol)
            h=history(int(owned[0].ticket))
            if after is None or any(int(o.ticket)==int(owned[0].ticket) for o in after) or h is None:return hold('Cancellation requires broker history reconciliation')
            if int(h.state) in (3,4):return finish(True,'Order filled during cancellation; position retained','triggered',data={'pending_state':'triggered','ticket':str(h.ticket)})
            if int(h.state) not in (2,6):return hold('Cancellation history not conclusive')
            return finish(True,'Pending order cancelled','cancelled',data={'pending_state':'cancelled','ticket':str(h.ticket)})
        step=float(info.volume_step);minimum=float(info.volume_min);maximum=float(info.volume_max)
        if not all(math.isfinite(v) and v>0 for v in (step,minimum,maximum)):return finish(False,'Invalid pending volume contract')
        volume=round(math.floor((p.target+1e-10)/step)*step,8)
        if not minimum<=volume<=maximum:return finish(False,'Pending volume outside broker constraints')
        if p.typeTime in (2,3) and p.expiration<=int(time.time()+broker_clock_offset):return finish(False,'Pending expiration is stale')
        if getattr(a,'margin_mode',2)!=2 and (any(int(x.magic)!=magic for x in positions) or any(int(x.magic)!=magic for x in orders)):
            return finish(False,'Netting symbol has unrelated exposure')
        desired=dict(price=p.price,sl=p.sl,tp=p.tp,stoplimit=p.stoplimit,type_time=p.typeTime,expiration=p.expiration)
        existing=owned[0] if owned else None
        if existing:
            # MT5 has no in-place type/volume edit. Cancel with a durable intent,
            # require definitive history and a flat source allocation, then place.
            if int(existing.type)!=p.orderType or abs(float(existing.volume_current)-volume)>step/4:
                previous_ticket=int(existing.ticket)
                result=submitted({'action':8,'order':previous_ticket})
                if result is None or result.retcode!=10009:return hold('Replacement cancellation uncertain')
                current_orders=mt5.orders_get(symbol=p.symbol);current_positions=mt5.positions_get(symbol=p.symbol);h=history(previous_ticket)
                if current_orders is None or current_positions is None or h is None or any(int(o.ticket)==previous_ticket for o in current_orders):return hold('Replacement cancellation not confirmed')
                if int(h.state) in (3,4) or any(int(x.magic)==magic for x in current_positions):return hold('Pending fill raced replacement; reconcile position before resizing')
                if int(h.state) not in (2,6):return hold('Replacement history not conclusive')
                db.execute("UPDATE pending_allocations SET phase='replacing',ticket=NULL WHERE scope=?",[scope]);db.commit()
                existing=None
        if existing:
            tolerance=float(info.point)/2
            if all(abs(float(getattr(existing,k,0))-v)<=tolerance for k,v in [('price_open',p.price),('sl',p.sl),('tp',p.tp),('price_stoplimit',p.stoplimit)]) and int(existing.type_time)==p.typeTime and int(existing.time_expiration)==p.expiration:
                return finish(True,'Pending order already synchronized',data={'ticket':str(existing.ticket),'pending_state':'active'})
            request=dict(action=7,order=int(existing.ticket),**desired)
        else:
            all_orders=mt5.orders_get();all_positions=mt5.positions_get()
            if all_orders is None or all_positions is None:return finish(False,'Account exposure unavailable')
            if len(all_orders)+len(all_positions)>=p.maxOpenTrades:return finish(False,'Account order/position limit reached')
            exposure=sum(float(x.volume) for x in all_positions)+sum(float(x.volume_current) for x in all_orders)
            cap=p.maxExposureLots if p.maxExposureLots is not None else p.maxVolume
            if not math.isfinite(exposure) or not math.isfinite(cap) or exposure+volume>cap+1e-9:return finish(False,'Pending gross exposure limit reached')
            equity=float(a.equity)
            if not math.isfinite(equity) or equity<=0:return finish(False,'Account equity unavailable')
            day=datetime.now(timezone.utc).date().isoformat();db.execute('INSERT OR IGNORE INTO daily_risk VALUES(?,?,?)',[account,day,equity]);db.commit()
            baseline=db.execute('SELECT equity FROM daily_risk WHERE account=? AND day=?',[account,day]).fetchone()[0]
            if 100*(baseline-equity)/baseline>=p.maxDailyDrawdown:return finish(False,'Daily drawdown limit reached')
            request=dict(action=5,type=p.orderType,volume=volume,type_filling=2,**desired)
        result=submitted(request)
        if result is None:return hold('Pending broker result uncertain')
        if result.retcode not in (10008,10009):return finish(False,'Broker rejected pending request','rejected',data={'retcode':int(result.retcode)})
        expected_ticket=int(existing.ticket) if existing else int(result.order)
        if expected_ticket<=0:return hold('Pending receipt lacks an order ticket')
        db.execute('UPDATE pending_allocations SET ticket=? WHERE scope=?',[expected_ticket,scope]);db.commit()
        after=mt5.orders_get(symbol=p.symbol)
        found=[r for r in (after or ()) if int(r.ticket)==expected_ticket and int(r.magic)==magic]
        if after is None or len(found)!=1:return hold('Pending order not confirmed in broker snapshot')
        o=found[0];tol=float(info.point)/2
        if int(o.type)!=p.orderType or abs(float(o.volume_current)-volume)>step/4 or any(abs(float(getattr(o,k,0))-v)>tol for k,v in [('price_open',p.price),('sl',p.sl),('tp',p.tp),('price_stoplimit',p.stoplimit)]) or int(o.type_time)!=p.typeTime or int(o.time_expiration)!=p.expiration:return hold('Pending broker state differs from target')
        return finish(True,'Pending order synchronized',data={'ticket':str(expected_ticket),'pending_state':'active','volume':volume})
    except Exception:
        row=db.execute('SELECT phase FROM pending_allocations WHERE scope=?',[scope]).fetchone()
        if row and row['phase'] in ('dispatching','replacing'):
            db.execute("UPDATE pending_allocations SET phase='held' WHERE scope=?",[scope]);db.commit()
            return reply(False,'Pending submission interrupted; reconcile history',uncertain=True)
        return reply(False,'Pending synchronization unavailable; no automatic retry')
    finally:db.close()
