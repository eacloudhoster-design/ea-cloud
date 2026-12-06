"""Official SDK driver for the existing account worker/reconciler.

No import, credential read or SDK call at module import/construction. Only a
private signed mode-specific session grant + owned journal can initialize the real SDK.
Simulation workers never import this driver. Operator-only offline issuance is supplied by session_authority.
"""
from contextlib import contextmanager,closing
from contextvars import ContextVar
from decimal import Decimal
import hashlib
import importlib
import math
import ntpath
import os
import re
from pathlib import Path
import sqlite3
import sys
import time
from threading import RLock
from types import SimpleNamespace
from typing import Literal

from pydantic import Field
from private_ipc import StrictModel,canonical,verify
from worker_state import StateLease
from broker_profiles import filling_policy
from trade_comment import valid_trade_comment


class Mt5IntegrationError(PermissionError):pass
class Mt5UnavailableError(Mt5IntegrationError):
    """Nonfinancial broker read unavailable; never permits an unverified order."""
    pass

def transient_read_failure(error):
    return isinstance(error,Mt5UnavailableError) or (isinstance(error,OSError) and not isinstance(error,Mt5IntegrationError)) or (isinstance(error,sqlite3.OperationalError) and (getattr(error,'sqlite_errorcode',0)&255) in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED))


def authorization_guard_denial(error):
    return isinstance(error,Mt5IntegrationError) and str(error) in ('SESSION_AUTHORIZATION_EXPIRED','EMERGENCY_STOP_ACTIVE')


class DemoSessionGrant(StrictModel):
    protocol: Literal['ea-mt5-demo-session-v1','ea-mt5-session-v1']
    scope: Literal['connect-read','connect-execute-demo','connect-execute-live']
    authorization_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    assignment_digest: str = Field(pattern=r'^[a-f0-9]{64}$')
    issued_ms: int = Field(gt=0)
    expires_ms: int = Field(gt=0)
    demo_daily_drawdown_waiver: bool = False
    previous_authorization: str | None = Field(default=None,max_length=8192)


def assignment_digest(config,gateway_id):
    if not re.fullmatch(r'[a-f0-9]{32}',gateway_id):raise Mt5IntegrationError('GATEWAY_ID_INVALID')
    metadata=config.model_dump()
    # New optional paths must not invalidate existing legacy grants/journals.
    for name in ('native_stop_directory','native_stop_mirror','risk_policy'):
        if metadata.get(name) is None:metadata.pop(name,None)
    if metadata.get('risk_policy') and metadata['risk_policy'].get('auto_symbol_mapping') is False:metadata['risk_policy'].pop('auto_symbol_mapping',None)
    return hashlib.sha256(canonical(dict(gateway_id=gateway_id,config=metadata))).hexdigest()


def state_binding(config,gateway_id,key):
    # Policy changes must never reset the account's journal, replay IDs or holds.
    identity={name:getattr(config,name) for name in ('broker','login','server','role','account_mode','terminal_path','journal_path','credential_ref')}
    return hashlib.sha256(canonical(dict(protocol='ea-sdk-journal-v2',account=identity,gateway_id=gateway_id,key_hash=hashlib.sha256(key).hexdigest()))).hexdigest()

def legacy_binding(digest,key):
    return hashlib.sha256(canonical(dict(assignment=digest,key_hash=hashlib.sha256(key).hexdigest()))).hexdigest()


def verify_session_grant(frame,key,config,gateway_id,now):
    try:
        if type(key) is not bytes or len(key)!=32:raise ValueError()
        grant=DemoSessionGrant.model_validate(verify(frame,key,'request'))
        if grant.assignment_digest!=assignment_digest(config,gateway_id):raise ValueError()
        if not 0<grant.expires_ms-grant.issued_ms<=3600000 or not grant.issued_ms<=now<grant.expires_ms:raise ValueError()
        if config.account_mode=='live' and grant.protocol!='ea-mt5-session-v1':raise ValueError()
        if grant.demo_daily_drawdown_waiver and (config.account_mode!='demo' or config.role!='client' or grant.scope!='connect-execute-demo'):raise ValueError()
        if grant.scope!='connect-read':
            if grant.scope!='connect-execute-'+config.account_mode:raise ValueError()
            if config.role!='client' or not config.enabled or not config.execution_approved:raise ValueError()
            if config.account_mode=='live' and config.risk_policy is None:raise ValueError()
        return grant
    except Exception:raise Mt5IntegrationError('SESSION_AUTHORIZATION_INVALID') from None


def load_official_sdk():
    if sys.platform!='win32' or sys.maxsize<=2**32:raise Mt5IntegrationError('WINDOWS_X64_REQUIRED')
    return importlib.import_module('MetaTrader5')


_CONSTANTS=frozenset(('ACCOUNT_TRADE_MODE_DEMO','ACCOUNT_MARGIN_MODE_RETAIL_HEDGING','POSITION_TYPE_BUY',
    'ORDER_TYPE_BUY','ORDER_TYPE_SELL','TRADE_ACTION_DEAL','TRADE_ACTION_SLTP','ORDER_TIME_GTC',
    'TRADE_RETCODE_DONE','TRADE_RETCODE_DONE_PARTIAL','ORDER_FILLING_FOK','ORDER_FILLING_IOC',
    'ORDER_FILLING_RETURN','SYMBOL_TRADE_EXECUTION_MARKET'))


class RealMt5Adapter:
    simulation=False
    def __init__(self,config,gateway_id,authorization_frame,verification_key,credential_provider,*,
                 stop_checker,clock=lambda:time.time_ns()//1000000,monotonic=time.monotonic,sdk_loader=load_official_sdk):
        # Revalidate immutable approved config; do not retain the mutable HTTP config object.
        self.__config=type(config).model_validate(config.model_dump())
        if not self.__config.expected_sdk_version:raise Mt5IntegrationError('PINNED_SDK_VERSION_REQUIRED')
        if self.__config.credential_ref.casefold() in ('api-token','gateway-id','mt5-session-verifier-key','mt5-session-authorization'):
            raise Mt5IntegrationError('INVALID_CREDENTIAL_REFERENCE')
        self.__digest=assignment_digest(self.__config,gateway_id)
        now=clock()
        self.__grant=verify_session_grant(authorization_frame,verification_key,self.__config,gateway_id,now)
        self.__binding=state_binding(self.__config,gateway_id,verification_key)
        self.__verification_key=verification_key
        self.__gateway_id=gateway_id
        self.__provider,self.__stop,self.__clock,self.__loader=credential_provider,stop_checker,clock,sdk_loader
        self.__sdk=None;self.__owner=None;self.__epoch=None;self.__claimed=False;self.__initialized=False
        self.__volatile_hold=False
        self.__highwater=now
        self.__monotonic=monotonic;self.__started=monotonic()
        self.__deadline=self.__started+(self.__grant.expires_ms-self.__highwater)/1000
        self.__permit=ContextVar('real_mt5_final_permit',default=None)
        self.__authority_lock=RLock()
        self.__request_stats=ContextVar('real_mt5_request_stats',default=None)

    def _metric(self,name,elapsed):
        stats=self.__request_stats.get()
        if stats is not None:
            stats[name]=stats.get(name,0)+max(0,round(elapsed*1000))
            stats[name+'_calls']=stats.get(name+'_calls',0)+1

    def request_metrics(self):return dict(self.__request_stats.get() or {})

    def attach_owner(self,owner):
        if type(owner) is not StateLease or owner.stream is None or owner.path!=Path(self.__config.journal_path+'.owner'):
            raise Mt5IntegrationError('JOURNAL_OWNERSHIP_REQUIRED')
        self.__owner=owner

    def __getattr__(self,name):
        if name not in _CONSTANTS or self.__sdk is None:raise AttributeError(name)
        return getattr(self.__sdk,name)

    def _authorized(self):
        # Serialize clock sampling and persisted fencing across SDK/status callers.
        started=time.monotonic()
        try:
            with self.__authority_lock:return self._authorized_locked()
        finally:self._metric('authority_ms',time.monotonic()-started)

    def _authorized_locked(self):
        if self.__owner is None or self.__owner.stream is None:raise Mt5IntegrationError('JOURNAL_OWNERSHIP_REQUIRED')
        elapsed=self.__monotonic()
        if not self.__started<=elapsed<self.__deadline:raise Mt5IntegrationError('SESSION_AUTHORIZATION_EXPIRED')
        now=self.__clock()
        if type(now) is not int or now<self.__highwater or not self.__grant.issued_ms<=now<self.__grant.expires_ms:raise Mt5IntegrationError('SESSION_AUTHORIZATION_EXPIRED')
        self.__highwater=now
        if self.__stop() is not False:raise Mt5IntegrationError('EMERGENCY_STOP_ACTIVE')
        if self.__epoch is not None:
            with closing(sqlite3.connect(self.__config.journal_path,timeout=.1)) as db:
                # One conditional durable write, preserving every-call fencing
                # and clock high-water checks; never overwrite a changed epoch.
                with db:
                    row=db.execute('UPDATE real_sdk_state SET highwater_ms=? WHERE id=1 AND binding=? AND epoch=? AND highwater_ms<=? RETURNING id',[now,self.__binding,self.__epoch,now]).fetchone()
                    if not row:raise Mt5IntegrationError('STALE_SESSION_FENCE')

    def _claim(self):
        with self.__authority_lock:return self._claim_locked()

    def _claim_locked(self):
        if self.__claimed:return
        with closing(sqlite3.connect(self.__config.journal_path,timeout=.1)) as db:
            db.execute('PRAGMA synchronous=FULL');db.execute('BEGIN IMMEDIATE')
            exists=db.execute("SELECT 1 FROM sqlite_master WHERE name='real_sdk_state'").fetchone()
            witness=Path(self.__config.journal_path+'.real-sdk-binding')
            if exists:
                if witness.is_symlink():raise Mt5IntegrationError('SESSION_LEDGER_WITNESS_MISMATCH')
                if witness.read_text()!=self.__binding:self._transition_binding(db,witness)
            elif witness.exists():raise Mt5IntegrationError('SESSION_LEDGER_MISSING')
            if not exists:
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='sdk_adapter_installation'").fetchone():raise Mt5IntegrationError('SIMULATION_JOURNAL_FORBIDDEN')
                db.execute('CREATE TABLE real_sdk_state(id INTEGER PRIMARY KEY CHECK(id=1),binding TEXT,epoch INTEGER,held INTEGER,highwater_ms INTEGER)')
                db.execute('CREATE TABLE real_sdk_authorizations(id_hash TEXT PRIMARY KEY,scope TEXT,issued_ms INTEGER,expires_ms INTEGER,accepted_ms INTEGER,epoch INTEGER)')
                db.execute('INSERT INTO real_sdk_state VALUES(1,?,0,0,0)',[self.__binding])
                # A missing/replaced journal must not silently reset replay/hold state.
                with witness.open('x') as stream:
                    stream.write(self.__binding);stream.flush();os.fsync(stream.fileno())
            row=db.execute('SELECT binding,epoch,highwater_ms FROM real_sdk_state WHERE id=1').fetchone()
            if not row or row[0]!=self.__binding or self.__clock()<row[2]:raise Mt5IntegrationError('SESSION_ASSIGNMENT_CONFLICT')
            aid=hashlib.sha256(self.__grant.authorization_id.encode()).hexdigest()
            if db.execute('SELECT 1 FROM real_sdk_authorizations WHERE id_hash=?',[aid]).fetchone():raise Mt5IntegrationError('SESSION_AUTHORIZATION_REPLAYED')
            self.__epoch=row[1]+1
            db.execute('INSERT INTO real_sdk_authorizations VALUES(?,?,?,?,?,?)',[aid,self.__grant.scope,self.__grant.issued_ms,self.__grant.expires_ms,self.__clock(),self.__epoch])
            db.execute('UPDATE real_sdk_state SET epoch=?,highwater_ms=? WHERE id=1',[self.__epoch,self.__clock()]);db.commit()
        self.__claimed=True

    def renew_session(self,frame):
        # Only the root-held signing key can extend this exact assignment.
        # No SDK initialization, epoch reset, policy change or order is involved.
        with self.__authority_lock:
            self._authorized_locked()
            if not self.__claimed or self.held:raise Mt5IntegrationError('SESSION_RENEWAL_HELD')
            now=self.__clock();grant=verify_session_grant(frame,self.__verification_key,self.__config,self.__gateway_id,now)
            if grant.scope!=self.__grant.scope or grant.demo_daily_drawdown_waiver or self.__grant.demo_daily_drawdown_waiver or grant.issued_ms<self.__grant.issued_ms or grant.expires_ms<=self.__grant.expires_ms:raise Mt5IntegrationError('SESSION_RENEWAL_REFUSED')
            aid=hashlib.sha256(grant.authorization_id.encode()).hexdigest()
            with closing(sqlite3.connect(self.__config.journal_path,timeout=.1)) as db:
                with db:
                    row=db.execute('SELECT binding,epoch,held FROM real_sdk_state WHERE id=1').fetchone()
                    if row!=(self.__binding,self.__epoch,0):raise Mt5IntegrationError('STALE_SESSION_FENCE')
                    if db.execute('SELECT 1 FROM real_sdk_authorizations WHERE id_hash=?',[aid]).fetchone():raise Mt5IntegrationError('SESSION_AUTHORIZATION_REPLAYED')
                    db.execute('INSERT INTO real_sdk_authorizations VALUES(?,?,?,?,?,?)',[aid,grant.scope,grant.issued_ms,grant.expires_ms,now,self.__epoch])
            self.__grant=grant
            self.__deadline=self.__monotonic()+(grant.expires_ms-now)/1000
            return dict(renewed=True,expires_ms=grant.expires_ms,orders_submitted=0)

    def _transition_binding(self,db,witness):
        # Only a root-signed predecessor already consumed by this very ledger
        # can bridge a v1 policy-dependent binding. Expiry is historical here;
        # the NEW grant was separately checked for current execution authority.
        try:
            previous=DemoSessionGrant.model_validate(verify(self.__grant.previous_authorization.encode(),self.__verification_key,'request'))
            old=legacy_binding(previous.assignment_digest,self.__verification_key)
            if witness.read_text()!=old:raise ValueError()
            aid=hashlib.sha256(previous.authorization_id.encode()).hexdigest()
            accepted=db.execute('SELECT scope,issued_ms,expires_ms FROM real_sdk_authorizations WHERE id_hash=?',[aid]).fetchone()
            if not accepted or tuple(accepted)!=(previous.scope,previous.issued_ms,previous.expires_ms):raise ValueError()
            row=db.execute('SELECT binding FROM real_sdk_state WHERE id=1').fetchone()
            db.execute('CREATE TABLE IF NOT EXISTS real_sdk_binding_transitions(old_binding TEXT PRIMARY KEY,new_binding TEXT NOT NULL,authorization_hash TEXT NOT NULL,accepted_ms INTEGER NOT NULL)')
            if row and row[0]==old:
                db.execute('INSERT INTO real_sdk_binding_transitions VALUES(?,?,?,?)',[old,self.__binding,aid,self.__clock()])
                db.execute('UPDATE real_sdk_state SET binding=? WHERE id=1 AND binding=?',[self.__binding,old])
                db.commit() # Durable transition before replacing its witness.
                db.execute('BEGIN IMMEDIATE')
            elif not row or row[0]!=self.__binding or not db.execute('SELECT 1 FROM real_sdk_binding_transitions WHERE old_binding=? AND new_binding=? AND authorization_hash=?',[old,self.__binding,aid]).fetchone():raise ValueError()
            temporary=witness.with_name(witness.name+'.transition')
            try:fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            except FileExistsError:
                if temporary.is_symlink() or temporary.read_text()!=self.__binding:raise ValueError()
            else:
                with os.fdopen(fd,'w') as stream:stream.write(self.__binding);stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,witness)
        except Exception:raise Mt5IntegrationError('SESSION_LEDGER_TRANSITION_REFUSED') from None

    def _hold(self):
        if not self.__volatile_hold and self.__epoch is not None:
            try:
                import traceback,json
                frames=[dict(file=Path(f.filename).name,function=f.name,line=f.lineno) for f in traceback.extract_stack(limit=8)[:-1]]
                with closing(sqlite3.connect(self.__config.journal_path,timeout=.1)) as db:
                    with db:
                        db.execute('CREATE TABLE IF NOT EXISTS real_sdk_hold_events(id INTEGER PRIMARY KEY,binding TEXT,epoch INTEGER,observed_ms INTEGER,frames TEXT)')
                        db.execute('INSERT INTO real_sdk_hold_events(binding,epoch,observed_ms,frames) VALUES(?,?,?,?)',[self.__binding,self.__epoch,self.__clock(),json.dumps(frames)])
            except Exception:pass # The durable marker remains the fallback.
        self.__volatile_hold=True
        if self.__epoch is not None:
            try:
                with Path(self.__config.journal_path+'.real-sdk-hold').open('x') as stream:
                    stream.write('REVIEW_REQUIRED');stream.flush();os.fsync(stream.fileno())
            except FileExistsError:pass
            except OSError:pass
        if self.__epoch is not None:
            try:
                with closing(sqlite3.connect(self.__config.journal_path,timeout=.1)) as db:
                    with db:db.execute('UPDATE real_sdk_state SET held=1 WHERE binding=?',[self.__binding])
            except Exception:pass

    @property
    def held(self):
        if self.__volatile_hold or os.path.lexists(self.__config.journal_path+'.real-sdk-hold'):return True
        if self.__epoch is None:return False
        try:
            with closing(sqlite3.connect(self.__config.journal_path,timeout=.1)) as db:
                row=db.execute('SELECT held FROM real_sdk_state WHERE binding=?',[self.__binding]).fetchone()
            return not row or row[0]!=0
        except Exception:return True

    @property
    def execution_authorized(self):
        try:self._authorized();return self.__grant.scope=='connect-execute-'+self.__config.account_mode and not self.held
        except Exception:return False

    @property
    def demo_daily_drawdown_waiver(self):
        return self.__grant.demo_daily_drawdown_waiver and self.__config.account_mode=='demo' and self.execution_authorized

    def initialize(self,path,*,login,password,server,portable,timeout):
        self.__request_stats.set({})
        initialize_started=self.__monotonic()
        try:
            self._authorized()
            cfg=self.__config
            if (path,login,server,portable)!=(cfg.terminal_path,cfg.login,cfg.server,True) or not 1<=timeout<=15000:
                raise Mt5IntegrationError('SESSION_SWITCH_FORBIDDEN')
            self._claim();self._authorized()
            with closing(sqlite3.connect(cfg.journal_path,timeout=.1)) as db:
                if db.execute("SELECT 1 FROM allocations WHERE phase IN ('dispatching','reconciled_hold','external_reduction') LIMIT 1").fetchone():self._hold()
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='pending_allocations'").fetchone() and db.execute("SELECT 1 FROM pending_allocations WHERE phase IN ('dispatching','replacing','held') LIMIT 1").fetchone():self._hold()
            if self.__initialized:
                # Keep only this lease-bound SDK session. Every request still
                # validates grant, fence, holds, exact terminal and account.
                _,terminal=self._identity(allow_disconnected=True)
                if terminal.connected:return True
                # Reconnect only the still-identical, lease-bound terminal.
                self.__sdk.shutdown();self.__initialized=False
            if self.__sdk is None:self.__sdk=self.__loader()
            if getattr(self.__sdk,'__version__',None)!=cfg.expected_sdk_version:raise Mt5IntegrationError('SDK_VERSION_MISMATCH')
            # Credential reference resolves only after private authorization and ownership.
            secret=self.__provider()
            if type(secret) is not str or not secret:raise Mt5IntegrationError('CREDENTIAL_UNAVAILABLE')
            if not self.__sdk.initialize(cfg.terminal_path,login=cfg.login,password=secret,server=cfg.server,portable=True,timeout=timeout):
                raise Mt5IntegrationError('TERMINAL_INITIALIZATION_FAILED')
            self.__initialized=True;self._identity();return True
        except Exception as error:
            # Initialization has not dispatched an order. A refused SDK connection
            # or a busy read/fence database is retryable, never an unknown fill.
            # Identity, assignment, replay and existing uncertainty holds stay strict.
            busy=isinstance(error,sqlite3.OperationalError) and (getattr(error,'sqlite_errorcode',0)&255) in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)
            unavailable=isinstance(error,Mt5UnavailableError) or (isinstance(error,Mt5IntegrationError) and str(error)=='TERMINAL_INITIALIZATION_FAILED')
            if not (authorization_guard_denial(error) or busy or unavailable):self._hold()
            try:
                code=str(error) if isinstance(error,Mt5IntegrationError) else ('JOURNAL_BUSY' if busy else type(error).__name__)
                # Closed internal codes only; never persist a vendor error message.
                if code not in ('TERMINAL_INITIALIZATION_FAILED','JOURNAL_BUSY','SESSION_AUTHORIZATION_EXPIRED','EMERGENCY_STOP_ACTIVE'):code='INITIALIZATION_REVIEW_REQUIRED'
                diagnostic=dict(observed_ms=self.__clock(),code=code,retryable=bool(busy or unavailable))
                target=Path(self.__config.journal_path+'.initialization-status.json')
                fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
                with os.fdopen(fd,'w') as stream:__import__('json').dump(diagnostic,stream)
            except Exception:pass
            self.shutdown()
            raise Mt5IntegrationError('SESSION_INITIALIZATION_REFUSED') from None
        finally:self.__last_initialize_ms=max(0,round((self.__monotonic()-initialize_started)*1000))

    def _identity(self,allow_disconnected=False):
        # Expiry/Stop is denial of authority, not evidence of an unknown fill.
        self._authorized()
        try:
            if not self.__initialized:raise Mt5UnavailableError('SESSION_NOT_INITIALIZED')
            identity_started=time.monotonic()
            try:account=self.__sdk.account_info();terminal=self.__sdk.terminal_info()
            finally:self._metric('identity_sdk_ms',time.monotonic()-identity_started)
            cfg=self.__config
            norm=lambda p:ntpath.normcase(ntpath.normpath(p))
            directory=norm(ntpath.dirname(cfg.terminal_path))
            if account is None or terminal is None:raise Mt5UnavailableError('BROKER_IDENTITY_UNAVAILABLE')
            if (account.login,account.server,account.trade_mode)!=(cfg.login,cfg.server,0 if cfg.account_mode=='demo' else 2) or account.margin_mode not in (0,1,2):
                self._hold();raise Mt5IntegrationError('ACCOUNT_MODE_IDENTITY_MISMATCH')
            if any(norm(getattr(terminal,k,''))!=directory for k in ('path','data_path')):
                self._hold();raise Mt5IntegrationError('TERMINAL_IDENTITY_MISMATCH')
            if not allow_disconnected and not terminal.connected:raise Mt5UnavailableError('BROKER_DISCONNECTED')
            return account,terminal
        except Mt5UnavailableError:raise
        except Exception as error:
            if isinstance(error,OSError) and not isinstance(error,Mt5IntegrationError):raise Mt5UnavailableError('BROKER_IDENTITY_UNAVAILABLE') from None
            self._hold();raise Mt5IntegrationError('SESSION_IDENTITY_UNAVAILABLE') from None

    def _read(self,name,*args,**kwargs):
        try:
            self._identity();started=time.monotonic()
            try:value=getattr(self.__sdk,name)(*args,**kwargs)
            finally:self._metric('read_'+name+'_ms',time.monotonic()-started)
            if value is None:raise Mt5UnavailableError('SDK_READ_UNAVAILABLE')
            self._identity();return value
        except Exception as error:
            if authorization_guard_denial(error) or isinstance(error,Mt5UnavailableError):raise
            if transient_read_failure(error):raise Mt5UnavailableError('SDK_READ_UNAVAILABLE') from None
            self._hold();raise Mt5IntegrationError('SDK_READ_FAILED') from None

    def account_info(self):return self._identity()[0]
    def terminal_info(self):return self._identity()[1]
    def symbols_get(self):return self._read('symbols_get')
    def symbol_info(self,symbol):return self._read('symbol_info',symbol)
    def symbol_info_tick(self,symbol):return self._read('symbol_info_tick',symbol)
    def symbol_select(self,symbol,selected):
        if not self.execution_authorized or selected is not True:raise Mt5IntegrationError('SYMBOL_SELECTION_NOT_AUTHORIZED')
        return self._read('symbol_select',symbol,True)
    def positions_get(self,**filters):return self._read('positions_get',**filters)
    def orders_get(self,**filters):return self._read('orders_get',**filters)
    def history_orders_get(self,*args,**filters):return self._read('history_orders_get',*args,**filters)
    def history_deals_get(self,*args,**filters):return self._read('history_deals_get',*args,**filters)
    def scanner_quote_tick(self,symbol):
        self._identity()
        value=self.__sdk.symbol_info_tick(symbol)
        self._identity()
        return value # A warming/unavailable quote cannot submit a trade.

    def scanner_order_check(self,request):
        # Non-transactional broker validation. Never forwards to order_send.
        if not self.execution_authorized:raise Mt5IntegrationError('EXECUTION_NOT_AUTHORIZED')
        if not isinstance(request,dict) or request.get('action') not in (1,5):raise Mt5IntegrationError('INVALID_ORDER_REQUEST')
        # order_check cannot submit a financial operation. A missing validation
        # result is unavailable preflight, not an ambiguous order outcome.
        # Identity failures still set their normal persistent safety hold.
        self._identity()
        started=time.monotonic()
        try:
            result=self.__sdk.order_check(request)
            error=self.__sdk.last_error() if result is None else None
            self.__scanner_check_error=int(error[0]) if error and type(error[0]) is int else None
        except Exception:
            self.__scanner_check_error=None
            raise Mt5IntegrationError('SDK_ORDER_CHECK_UNAVAILABLE') from None
        finally:self._metric('read_order_check_ms',time.monotonic()-started)
        self._identity()
        return result

    @property
    def scanner_check_error(self):return getattr(self,'_RealMt5Adapter__scanner_check_error',None)
    def order_calc_profit(self,*args):return self._read('order_calc_profit',*args)
    def order_calc_margin(self,*args):return self._read('order_calc_margin',*args)
    def version(self):return self._read('version')

    @contextmanager
    def execution_scope(self,permit):
        token=self.__permit.set(permit)
        try:yield
        finally:self.__permit.reset(token)

    def order_send(self,request):return self.send(request,request.get('symbol'))

    def _fresh_tick(self,symbol):
        tick=self.symbol_info_tick(symbol);stamp=getattr(tick,'time_msc',None)
        if type(stamp) is not int or stamp<=0:raise Mt5IntegrationError('QUOTE_CLOCK_UNVERIFIED')
        policy=self.__config.risk_policy
        offset=policy.quote_clock_offset_seconds if policy else 0
        age=(self.__clock()-stamp)/1000+offset
        if not -.25<=age<=(policy.max_quote_age_seconds if policy else 5):raise Mt5IntegrationError('STALE_BROKER_QUOTE')
        if any(type(getattr(tick,k,None)) not in (int,float) or not math.isfinite(getattr(tick,k)) or getattr(tick,k)<=0 for k in ('bid','ask')) or tick.ask<tick.bid:raise Mt5IntegrationError('INVALID_BROKER_QUOTE')
        return tick

    def _allocation_positions(self,symbol,magic):
        rows=[p for p in self.positions_get(symbol=symbol) if p.magic==magic]
        if len({p.ticket for p in rows})!=len(rows) or any(type(p.ticket) is not int or p.ticket<=0 or p.type not in (0,1) or not math.isfinite(p.volume) or p.volume<=0 or getattr(p,'symbol',symbol)!=symbol for p in rows):
            raise Mt5IntegrationError('ALLOCATION_SNAPSHOT_INVALID')
        return rows

    def send(self,request,symbol):
        if type(request) is dict and request.get('action') in (5,7,8):return self._send_pending(request,symbol)
        permit=self.__permit.get()
        if not self.execution_authorized or permit is None or permit() is not True:
            raise Mt5IntegrationError('GUARDED_GATEWAY_REQUIRED')
        allowed={'action','symbol','position','volume','type','price','sl','tp','magic','deviation','comment','type_time','type_filling'}
        if type(request) is not dict or set(request)-allowed or request.get('symbol')!=symbol or not valid_trade_comment(request.get('comment')):
            raise Mt5IntegrationError('INVALID_ORDER_REQUEST')
        order=dict(request);action=order.get('action')
        if type(action) is not int or action not in (1,6):raise Mt5IntegrationError('UNSUPPORTED_ORDER_ACTION')
        for field in ('volume','price','sl','tp'):
            if field in order and (type(order[field]) not in (int,float) or not math.isfinite(order[field]) or order[field]<0):raise Mt5IntegrationError('INVALID_ORDER_NUMBER')
        if type(symbol) is not str or not 1<=len(symbol)<=64 or symbol!=symbol.strip() or any(ord(c)<32 or ord(c)==127 for c in symbol):raise Mt5IntegrationError('INVALID_SYMBOL')
        if type(order.get('magic')) is not int or order['magic']<=0:raise Mt5IntegrationError('INVALID_ALLOCATION')
        if 'position' in order and (type(order['position']) is not int or order['position']<=0):raise Mt5IntegrationError('INVALID_POSITION')
        if action==6 and 'position' not in order:raise Mt5IntegrationError('POSITION_REQUIRED')
        if action==1 and (type(order.get('type')) is not int or order['type'] not in (0,1)):raise Mt5IntegrationError('INVALID_ORDER_SIDE')
        info=self.symbol_info(symbol)
        if getattr(info,'name',symbol)!=symbol:raise Mt5IntegrationError('SYMBOL_IDENTITY_MISMATCH')
        if action==1:
            volume=Decimal(str(order.get('volume',0)));step=Decimal(str(info.volume_step))
            if step<=0 or not Decimal(str(info.volume_min))<=volume<=Decimal(str(info.volume_max)) or volume%step:raise Mt5IntegrationError('BROKER_VOLUME_CONSTRAINT')
            order['type_filling']=filling_policy(self,info)
        if action==1:
            tick=self._fresh_tick(symbol);order['price']=tick.ask if order['type']==0 else tick.bid
        before=[SimpleNamespace(ticket=p.ticket,type=p.type,volume=float(p.volume),sl=p.sl,tp=p.tp) for p in self._allocation_positions(symbol,order['magic'])]
        if 'position' in order:
            selected=[p for p in before if p.ticket==order['position']]
            if len(selected)!=1 or (action==1 and (selected[0].type==order['type'] or order['volume']>selected[0].volume+1e-8)):
                raise Mt5IntegrationError('POSITION_OWNERSHIP_MISMATCH')
        account,terminal=self._identity()
        if not account.trade_allowed or not getattr(account,'trade_expert',False) or not terminal.trade_allowed or getattr(terminal,'tradeapi_disabled',True):raise Mt5IntegrationError('TERMINAL_TRADING_BLOCKED')
        if not self.execution_authorized or permit() is not True:raise Mt5IntegrationError('FINAL_EXECUTION_GATE_FAILED')
        try:
            check_started=self.__monotonic()
            check=self.__sdk.order_check(order)
            check_elapsed_ms=max(0,round((self.__monotonic()-check_started)*1000))
            if check is not None and type(check.retcode) is int and check.retcode in (10004,10006,10007,10013,10014,10015,10016,10017,10018,10019,10021,10022,10024,10026,10027,10030):
                # Conclusive pre-submission rejection: preserve the broker code,
                # never send, and do not invent an uncertain broker outcome.
                return SimpleNamespace(retcode=check.retcode,order=0,deal=0,volume=0.0,price=0.0,submission_started=False)
            if check is None or type(check.retcode) is not int or check.retcode!=0:
                raise Mt5IntegrationError('BROKER_ORDER_CHECK_FAILED')
            # Preflight itself may block or race with a stop/identity change.
            self._identity()
            if not self.execution_authorized or permit() is not True:raise Mt5IntegrationError('FINAL_EXECUTION_GATE_FAILED')
            send_started=self.__monotonic()
            receipt=self.__sdk.order_send(order)
            send_elapsed_ms=max(0,round((self.__monotonic()-send_started)*1000))
            if receipt is None:raise ValueError()
            retcode=receipt.retcode
            if type(retcode) is not int:raise ValueError()
            # Only conclusive outcomes are returned; timeout/placed/connection/unknown stay held.
            if retcode not in (10009,10010,10004,10006,10007,10013,10014,10015,10016,10017,10018,10019,10021,10022,10024,10026,10027,10030):raise ValueError()
            result={name:getattr(receipt,name,0) for name in ('retcode','order','deal','volume','price')}
            if any(type(result[k]) is not int for k in ('order','deal')):raise ValueError()
            if any(type(value) not in (int,float) or not math.isfinite(value) or value<0 for value in result.values()):raise ValueError()
            if action==1 and retcode in (10009,10010):
                if not result['order'] or not result['deal'] or not 0<result['volume']<=order['volume']+1e-8:raise ValueError()
                if retcode==10009 and abs(result['volume']-order['volume'])>1e-8:raise ValueError()
            self._identity()
            if permit() is not True:raise Mt5IntegrationError('RECEIPT_AFTER_EXECUTION_DEADLINE')
            observed=True
            if retcode==10009:
                after=self._allocation_positions(symbol,order['magic'])
                if action==1:
                    signed=lambda rows:sum(p.volume*(1 if p.type==0 else -1) for p in rows)
                    gross=lambda rows:sum(p.volume for p in rows)
                    expected=signed(before)+order['volume']*(1 if order['type']==0 else -1)
                    expected_gross=gross(before)+order['volume']*(-1 if 'position' in order else 1)
                    observed=abs(signed(after)-expected)<=1e-8 and abs(gross(after)-expected_gross)<=1e-8
                else:
                    position=next((p for p in after if p.ticket==order['position']),None)
                    observed=position is not None and abs(position.sl-order.get('sl',0))<=info.point/2 and abs(position.tp-order.get('tp',0))<=info.point/2
            if retcode==10010 or not observed:
                # A partial receipt or lagging position view cannot justify another
                # order. Preserve the receipt and hold; never chase the residual.
                self._hold();result['reconciliation_required']=True
            result['sdk_initialize_elapsed_ms']=self.__last_initialize_ms
            result['sdk_identity_elapsed_ms']=self.request_metrics().get('identity_sdk_ms',0)
            result['sdk_authority_elapsed_ms']=self.request_metrics().get('authority_ms',0)
            result['sdk_order_check_elapsed_ms']=check_elapsed_ms
            result['sdk_order_send_elapsed_ms']=send_elapsed_ms
            result['sdk_receipt_validation_elapsed_ms']=max(0,round((self.__monotonic()-send_started)*1000)-send_elapsed_ms)
            return SimpleNamespace(**result)
        except Exception:
            self._hold();return None

    def _send_pending(self,request,symbol):
        permit=self.__permit.get()
        if not self.execution_authorized or permit is None or permit() is not True:raise Mt5IntegrationError('GUARDED_GATEWAY_REQUIRED')
        allowed={'action','symbol','order','volume','type','price','stoplimit','sl','tp','magic','comment','type_time','type_filling','expiration'}
        if set(request)-allowed or request.get('symbol')!=symbol or not valid_trade_comment(request.get('comment')):raise Mt5IntegrationError('INVALID_PENDING_REQUEST')
        order=dict(request);action=order['action']
        if type(action) is not int or type(order.get('magic')) is not int or order['magic']<=0:raise Mt5IntegrationError('INVALID_ALLOCATION')
        if type(symbol) is not str or not 1<=len(symbol)<=64 or symbol!=symbol.strip() or any(ord(c)<32 for c in symbol):raise Mt5IntegrationError('INVALID_SYMBOL')
        for name in ('volume','price','stoplimit','sl','tp'):
            if name in order and (type(order[name]) not in (int,float) or not math.isfinite(order[name]) or order[name]<0):raise Mt5IntegrationError('INVALID_ORDER_NUMBER')
        if action in (7,8):
            if type(order.get('order')) is not int or order['order']<=0:raise Mt5IntegrationError('PENDING_TICKET_REQUIRED')
            found=[r for r in self.orders_get(symbol=symbol) if r.ticket==order['order'] and r.magic==order['magic']]
            if len(found)!=1 or found[0].type not in (2,3,4,5,6,7):raise Mt5IntegrationError('PENDING_OWNERSHIP_MISMATCH')
            if action==7 and any(k in order for k in ('volume','type','type_filling')):raise Mt5IntegrationError('PENDING_MODIFY_FIELDS_INVALID')
        if action!=8:
            self._fresh_tick(symbol)
            info=self.symbol_info(symbol)
            kind=order.get('type') if action==5 else found[0].type
            if type(kind) is not int or kind not in (2,3,4,5,6,7):raise Mt5IntegrationError('INVALID_PENDING_TYPE')
            if order.get('price',0)<=0 or (kind in (6,7))!=(order.get('stoplimit',0)>0):raise Mt5IntegrationError('INVALID_PENDING_PRICE')
            time_type=order.get('type_time');expiration=order.get('expiration')
            if type(time_type) is not int or time_type not in (0,1,2,3) or type(expiration) is not int or (time_type in (2,3) and expiration<=self.__clock()//1000+(self.__config.risk_policy.quote_clock_offset_seconds if self.__config.risk_policy else 0)) or (time_type in (0,1) and expiration!=0):raise Mt5IntegrationError('INVALID_PENDING_EXPIRATION')
            if not int(getattr(info,'expiration_mode',15))&(1<<time_type):raise Mt5IntegrationError('UNSUPPORTED_PENDING_LIFETIME')
            if action==5:
                order_flag=2 if kind in (2,3) else 4 if kind in (4,5) else 8
                if not int(getattr(info,'order_mode',127))&order_flag:raise Mt5IntegrationError('UNSUPPORTED_PENDING_TYPE')
                volume=Decimal(str(order.get('volume',0)));step=Decimal(str(info.volume_step))
                if step<=0 or not Decimal(str(info.volume_min))<=volume<=Decimal(str(info.volume_max)) or volume%step:raise Mt5IntegrationError('BROKER_VOLUME_CONSTRAINT')
                # MT5 specifies RETURN for pending orders regardless of execution mode.
                order['type_filling']=2
        a,t=self._identity()
        if not a.trade_allowed or not getattr(a,'trade_expert',False) or not t.trade_allowed or getattr(t,'tradeapi_disabled',True):raise Mt5IntegrationError('TERMINAL_TRADING_BLOCKED')
        try:
            check_started=self.__monotonic()
            check=self.__sdk.order_check(order)
            check_elapsed_ms=max(0,round((self.__monotonic()-check_started)*1000))
            if check is not None and type(check.retcode) is int and check.retcode in (10004,10006,10007,10013,10014,10015,10016,10017,10018,10019,10021,10022,10024,10026,10027,10030):
                # Conclusive pre-submission rejection: preserve the broker code,
                # never send, and do not invent an uncertain broker outcome.
                return SimpleNamespace(retcode=check.retcode,order=0,deal=0,volume=0.0,price=0.0,submission_started=False)
            if check is None or type(check.retcode) is not int or check.retcode!=0:raise Mt5IntegrationError('BROKER_ORDER_CHECK_FAILED')
            self._identity()
            if not self.execution_authorized or permit() is not True:raise Mt5IntegrationError('FINAL_EXECUTION_GATE_FAILED')
            send_started=self.__monotonic()
            receipt=self.__sdk.order_send(order)
            send_elapsed_ms=max(0,round((self.__monotonic()-send_started)*1000))
            if receipt is None or type(receipt.retcode) is not int:raise ValueError()
            if receipt.retcode not in (10008,10009,10010,10004,10006,10007,10013,10014,10015,10016,10017,10018,10019,10021,10022,10024,10025,10026,10027,10030):raise ValueError()
            result={name:getattr(receipt,name,0) for name in ('retcode','order','deal','volume','price')}
            if any(type(result[k]) is not int for k in ('order','deal')) or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in result.values()):raise ValueError()
            self._identity()
            if permit() is not True:raise ValueError()
            if receipt.retcode==10010:
                self._hold();result['reconciliation_required']=True
            result['sdk_initialize_elapsed_ms']=self.__last_initialize_ms
            result['sdk_identity_elapsed_ms']=self.request_metrics().get('identity_sdk_ms',0)
            result['sdk_authority_elapsed_ms']=self.request_metrics().get('authority_ms',0)
            result['sdk_order_check_elapsed_ms']=check_elapsed_ms
            result['sdk_order_send_elapsed_ms']=send_elapsed_ms
            result['sdk_receipt_validation_elapsed_ms']=max(0,round((self.__monotonic()-send_started)*1000)-send_elapsed_ms)
            return SimpleNamespace(**result)
        except Exception:
            self._hold();return None

    def release_request(self):
        # Called under the worker lock. Expiry/revocation/identity failure closes
        # IPC; process lifespan cleanup always calls actual shutdown separately.
        try:
            # A failed read-only initialize has already closed IPC. Do not turn
            # SESSION_NOT_INITIALIZED into a durable unknown-fill hold here.
            if self.__initialized and self.execution_authorized:
                # Known account/path may disconnect between a status read and
                # cleanup. The next request reconnects under the same grant.
                self._identity(allow_disconnected=True);return
        except Exception:pass
        self.shutdown()

    def shutdown(self):
        if self.__sdk is not None:
            try:self.__sdk.shutdown()
            except Exception:self._hold()
        self.__initialized=False
