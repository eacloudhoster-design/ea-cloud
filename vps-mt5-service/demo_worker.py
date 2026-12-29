"""One signed MT5 account session per dedicated Windows/Wine prefix/process."""
import hmac,json,os,sys,threading,ntpath,stat,time
from contextlib import asynccontextmanager
from worker_state import StateLease,bind_identity
from pathlib import Path
from http_guard import PrivateHttpGuard
from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel,Field,SecretStr
from typing import Literal
from observer_sync import ObserverSync,SyncJournal,synchronize,ConnectionFailure
from broker_profiles import filling_policy
from symbol_resolution import resolve_symbol,allowed_symbol
from pending_sync import PendingSync,synchronize_pending,schema as pending_schema

class AccountRiskPolicy(BaseModel):
    model_config={'extra':'forbid','allow_inf_nan':False,'validate_default':True}
    tenant_id:str=Field(min_length=1,max_length=128)
    # Source hashes and exact broker symbols are private operator assignments.
    allowed_sources:dict[str,list[str]]=Field(min_length=1)
    # Explicit canonical/input symbol to the exact broker contract name.
    symbol_map:dict[str,str]=Field(default_factory=dict)
    auto_symbol_mapping:bool=False
    pending_expiration_offsets:dict[str,int]=Field(default_factory=dict)
    specified_day_as_datetime:bool=False
    max_quote_age_seconds:float=Field(default=5.0,gt=0,le=60)
    # Broker timestamp minus UTC; +7200 means broker wall clock is two hours ahead.
    quote_clock_offset_seconds:float=Field(default=0.0,ge=-86400,le=86400)
    risk_percent_cap:float|None=Field(default=None,gt=0,le=100)
    cost_reserve_per_lot:float|None=Field(default=None,gt=0)
    max_volume:float=Field(gt=0)
    max_exposure_lots:float=Field(gt=0)
    max_open_trades:int=Field(gt=0)
    max_daily_drawdown:float=Field(gt=0,le=100)

class DemoAccount(BaseModel):
    risk_policy:AccountRiskPolicy|None=None
    broker:Literal['deriv','exness','justmarkets','xm','rcg','puprime']
    login:int=Field(gt=0)
    server:str=Field(min_length=1)
    terminal_path:str=Field(min_length=1)
    journal_path:str=Field(min_length=1)
    enabled:bool=False
    account_mode:Literal['demo','live']='demo'
    role:Literal['mentor','client']='client'
    execution_approved:bool=False
    expected_sdk_version:str|None=Field(default=None,pattern=r'^5\.0\.[0-9]{1,6}$')
    native_stop_directory:str|None=Field(default=None,min_length=1,max_length=200)
    native_stop_mirror:str|None=Field(default=None,min_length=1,max_length=200)
    credential_ref:str=Field(default='broker-password',pattern=r'^[a-zA-Z0-9_-]{1,64}$')

class AccountCheck(BaseModel):
    login:int=Field(gt=0)
    server:str=Field(min_length=1,max_length=256)
    password:SecretStr=Field(min_length=1,max_length=1024)

class SessionRenewRequest(AccountCheck):
    authorization:SecretStr=Field(min_length=1,max_length=16384)

class ScannerQuoteRequest(AccountCheck):
    symbol:str=Field(min_length=1,max_length=64)

class ScannerCheckRequest(ScannerQuoteRequest):
    direction:Literal['BUY','SELL']
    orderType:Literal['MARKET','BUY LIMIT','SELL LIMIT']
    entry:float=Field(gt=0,allow_inf_nan=False)
    stopLoss:float=Field(gt=0,allow_inf_nan=False)
    takeProfit:float=Field(gt=0,allow_inf_nan=False)
    volume:float=Field(gt=0,allow_inf_nan=False)

class SizingRequest(AccountCheck):
    symbol:str=Field(min_length=1,max_length=64)
    side:Literal[0,1]
    method:Literal['fixed','multiplier','equity_ratio','risk_percent']
    volume:float|None=None
    source_equity:float|None=None
    multiplier:float=1
    risk_percent:float|None=None
    stop_loss:float|None=None
    cost_per_lot:float|None=None
    entry_price:float|None=None
    max_lots:float=Field(gt=0)

def emergency_stop_active():
    root=Path(r'Z:\etc\ea-cloud\acceptance') if sys.platform=='win32' else Path('/etc/ea-cloud/acceptance')
    try:
        before=root.lstat()
        # Absence of a latch is evidence only inside a verified directory.
        # lstat rejects a redirected directory; listing also sees dangling latches.
        if not stat.S_ISDIR(before.st_mode):return True
        if sys.platform!='win32' and (before.st_uid!=0 or before.st_mode&0o022):return True
        names={entry.name for entry in root.iterdir()}
        if names.intersection(('XAUUSD.STOP','XAUUSD.CLEANUP_STOP')):return True
        after=root.lstat()
        # A disappeared/replaced directory or changed protection is not a clear state.
        identity=lambda meta:(meta.st_dev,meta.st_ino,meta.st_mode,meta.st_uid)
        return identity(before)!=identity(after)
    except (FileNotFoundError,NotADirectoryError):
        if sys.platform=='win32':
            # Wine reports ENOENT when this account cannot traverse root's 0700
            # directory. Only fresh root attestation of that directory can resolve
            # this ambiguity; absent/untrusted/stale attestations still stop.
            from execution_gates import mirrored_stop_active,MIRROR
            path=Path('Z:'+str(MIRROR).replace('/','\\'))
            return mirrored_stop_active(path,require_directory_verified=True) is not False
        # Even a recently clear mirror must not override a known missing directory.
        return True
    except OSError:
        # The private directory may be unreadable to Wine. Retain the existing
        # root-published, fixed-path, freshness-checked fallback in that case.
        from execution_gates import mirrored_stop_active,MIRROR
        path=Path('Z:'+str(MIRROR).replace('/','\\')) if sys.platform=='win32' else MIRROR
        try:return mirrored_stop_active(path) is not False
        except (OSError,ValueError,TypeError):return True

def create_demo_app(config,mt5,password,token,stop_checker=None):
    if len(token)<32 or not password:raise ValueError('Secure account credentials required')
    stop_checker=stop_checker or emergency_stop_active
    lock=threading.Lock();journal=SyncJournal(config.journal_path)
    lease=StateLease(config.journal_path)
    identity={field:getattr(config,field) for field in ('broker','login','server','role','account_mode')}
    identity.update(terminal_path=ntpath.normcase(ntpath.normpath(config.terminal_path)))
    def bound():bind_identity(journal,identity)
    @asynccontextmanager
    async def lifespan(app):
        lease.acquire()
        try:
            db=journal.open()
            try:pending_schema(db)
            finally:db.close()
            bound()
            if hasattr(mt5,'attach_owner'):mt5.attach_owner(lease)
            yield
        finally:
            getattr(mt5,'shutdown',lambda:None)();lease.close()
    app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
    @app.middleware('http')
    async def guard(request:Request,call_next):
        if not hmac.compare_digest(request.headers.get('authorization','').encode(),('Bearer '+token).encode()):
            return JSONResponse({'success':False,'message':'Unauthorized'},status_code=401)
        if getattr(app.state,'operational_mode',None)=='standby' and request.url.path!='/livez':
            return JSONResponse({'success':False,'code':'STANDBY_HAS_NO_SDK_CONTROLLER','submission_started':False,'retriable':False},status_code=503)
        if not config.enabled and request.url.path not in ('/livez','/v1/account-status','/v1/account-snapshot','/v1/size-position'):return JSONResponse({'success':False,'message':'Account worker disabled'},status_code=503)
        if request.url.path.startswith('/observer/') and (not config.execution_approved or config.role!='client'):
            return JSONResponse({'success':False,'message':'Execution not approved for this account','retriable':False},status_code=503)
        if request.url.path.startswith('/observer/') and stop_checker():
            return JSONResponse({'success':False,'message':'Emergency stop active','retriable':False,'submission_started':False},status_code=503)
        request.state.execution_deadline=time.monotonic()+15
        started=time.monotonic()
        try:
            response=await call_next(request)
            response.headers['x-ea-worker-elapsed-ms']=str(round((time.monotonic()-started)*1000))
            return response
        except Exception as error:
            # Keep private evidence without serializing exception messages, locals,
            # broker credentials, request bodies or session grants.
            import traceback
            diagnostic={'observed_at':time.time(),'method':request.method,'path':request.url.path,
                'error_type':type(error).__name__,'frames':[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(error.__traceback__)]}
            try:
                path=Path(config.journal_path+'.request-error.json')
                fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
                with os.fdopen(fd,'w') as stream:json.dump(diagnostic,stream)
            except OSError:pass
            readonly=request.method=='GET'
            return JSONResponse({'success':False,'code':'WORKER_INTERNAL_ERROR','message':'Private worker diagnostics require review','uncertain':not readonly,'submission_started':not readonly,'retriable':False},status_code=503)
    @app.exception_handler(RequestValidationError)
    async def validation(request,exc):return JSONResponse({'success':False,'message':'Invalid request'},status_code=422)
    def private_password():return password() if callable(password) else password
    def _connected():
        if not mt5.initialize(config.terminal_path,login=config.login,password=private_password(),server=config.server,portable=True,timeout=15000):
            return 'MT5 initialization failed'
        info=mt5.account_info();terminal=mt5.terminal_info()
        if not info or info.login!=config.login or info.server!=config.server:
            return 'Account identity mismatch'
        if getattr(info,'trade_mode',None)!=(0 if config.account_mode=='demo' else 2):
            return 'Verified account mode does not match signed configuration'
        if not terminal or not terminal.connected:return 'Broker disconnected'
        expected=ntpath.normcase(ntpath.normpath(ntpath.dirname(config.terminal_path)))
        if any(ntpath.normcase(ntpath.normpath(getattr(terminal,field,'')))!=expected for field in ('path','data_path')):
            return 'Portable terminal directory mismatch'
        return None
    def connected():
        try:return _connected()
        except Exception as error:
            safe_codes={'EMERGENCY_STOP_ACTIVE','SESSION_INITIALIZATION_REFUSED','SESSION_IDENTITY_UNAVAILABLE','SDK_READ_FAILED','STALE_SESSION_FENCE','SESSION_AUTHORIZATION_EXPIRED','JOURNAL_OWNERSHIP_REQUIRED','SESSION_ASSIGNMENT_CONFLICT','SESSION_LEDGER_WITNESS_MISMATCH','SESSION_LEDGER_MISSING','SESSION_AUTHORIZATION_REPLAYED','SDK_VERSION_MISMATCH','CREDENTIAL_UNAVAILABLE','TERMINAL_INITIALIZATION_FAILED','ACCOUNT_MODE_IDENTITY_MISMATCH','TERMINAL_IDENTITY_MISMATCH','WINDOWS_X64_REQUIRED','SESSION_NOT_INITIALIZED','SESSION_SWITCH_FORBIDDEN','SDK_READ_UNAVAILABLE'}
            chain=[];seen=set();current=error
            while current is not None and id(current) not in seen and len(chain)<8:
                seen.add(id(current));code=str(current)
                chain.append({'type':type(current).__name__,**({'code':code} if type(current).__name__=='Mt5IntegrationError' and code in safe_codes else {})})
                current=current.__cause__ or current.__context__
            try:
                fd=os.open(config.journal_path+'.connection-error.json',os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
                with os.fdopen(fd,'w') as stream:json.dump({'observed_at':time.time(),'chain':chain},stream)
            except OSError:pass
            return 'Authorized terminal session unavailable'
    def credential_matches(payload):
        try:return payload.login==config.login and payload.server==config.server and hmac.compare_digest(payload.password.get_secret_value().encode(),private_password().encode())
        except Exception:return None
    @app.get('/livez')
    def liveness():
        # Hosting probes must not load the SDK or authenticate to a broker.
        return JSONResponse({'service':'account-worker','process_alive':lease.stream is not None,
            'sdk_checked':False,'operational_mode':getattr(app.state,'operational_mode','session'),'sdk_dispatch_permitted':getattr(app.state,'operational_mode','session')!='standby','execution_readiness_claimed':False},status_code=200 if lease.stream is not None else 503)
    def scanner_snapshot(payload,check=False):
        if credential_matches(payload) is not True:return JSONResponse({'success':False,'message':'Account proof unavailable'},status_code=403)
        policy=config.risk_policy
        symbol=policy.symbol_map.get(payload.symbol,payload.symbol) if policy else payload.symbol
        if policy is None or (not policy.auto_symbol_mapping and not allowed_symbol(symbol,[s for symbols in policy.allowed_sources.values() for s in symbols])):
            return JSONResponse({'success':False,'message':'Symbol outside signed account policy'},status_code=403)
        with lock:
            try:
                if connected():raise ValueError('Account unavailable')
                if policy.auto_symbol_mapping:symbol=resolve_symbol(symbol,[v.name for v in mt5.symbols_get() if allowed_symbol(v.name,[s for symbols in policy.allowed_sources.values() for s in symbols])])
                if not mt5.symbol_select(symbol,True):raise ValueError('Symbol unavailable')
                info,tick,account,terminal=mt5.symbol_info(symbol),getattr(mt5,'scanner_quote_tick',mt5.symbol_info_tick)(symbol),mt5.account_info(),mt5.terminal_info()
                positions,orders=mt5.positions_get(symbol=symbol),mt5.orders_get(symbol=symbol)
                if tick is None:raise ValueError('MT5_QUOTES_UNAVAILABLE')
                if any(v is None for v in (info,account,terminal,positions,orders)):raise ValueError('Broker data unavailable')
                quote_age=time.time()*1000-(tick.time_msc-policy.quote_clock_offset_seconds*1000)
                if not all(__import__('math').isfinite(v) and v>0 for v in (tick.bid,tick.ask,tick.time_msc)) or tick.ask<tick.bid or not -5000<=quote_age<=5000:raise ValueError('MT5_QUOTES_UNAVAILABLE')
                q=dict(symbol=symbol,bid=tick.bid,ask=tick.ask,timeMs=int(tick.time_msc-policy.quote_clock_offset_seconds*1000),
                    digits=info.digits,point=info.point,tickSize=info.trade_tick_size,stopsLevel=info.trade_stops_level,
                    minLot=info.volume_min,maxLot=info.volume_max,lotStep=info.volume_step,volumeLimit=info.volume_limit,
                    openVolume=sum(p.volume for p in positions)+sum(o.volume_current for o in orders),connected=bool(terminal.connected),
                    tradeAllowed=bool(terminal.trade_allowed and account.trade_allowed and account.trade_expert and not terminal.tradeapi_disabled and stop_checker() is False),
                    marketOpen=None,marketOrders=bool(info.order_mode&1),limitOrders=bool(info.order_mode&2),
                    tradeMode={0:'disabled',1:'long_only',2:'short_only',3:'close_only',4:'full'}.get(info.trade_mode,'disabled'))
                checked=False
                if check:
                    if payload.volume>policy.max_volume:raise ValueError('Account lot cap exceeded')
                    pending=payload.orderType!='MARKET';buy=payload.direction=='BUY'
                    if (payload.orderType=='BUY LIMIT' and (not buy or payload.entry>=tick.ask)) or (payload.orderType=='SELL LIMIT' and (buy or payload.entry<=tick.bid)):raise ValueError('Pending direction mismatch')
                    req=dict(action=5 if pending else 1,symbol=symbol,volume=payload.volume,type=(2 if buy else 3) if pending else (0 if buy else 1),
                        price=payload.entry if pending else (tick.ask if buy else tick.bid),sl=payload.stopLoss,tp=payload.takeProfit,type_time=0,
                        type_filling=2 if pending else filling_policy(mt5,info))
                    result=mt5.scanner_order_check(req);checked=result is not None and result.retcode==0
                    if result is not None and result.retcode==10018:q['marketOpen']=False
                return dict(quote=q,requestedSymbol=payload.symbol,brokerChecked=checked,checkErrorCode=getattr(mt5,'scanner_check_error',None) if check else None,financial_orders_submitted=0)
            except Exception as error:return JSONResponse({'success':False,'code':'MT5_QUOTES_UNAVAILABLE' if str(error)=='MT5_QUOTES_UNAVAILABLE' else 'BROKER_PREFLIGHT_UNAVAILABLE','message':'Broker quote or order check unavailable; verify account permissions and contract'},status_code=409)
            finally:getattr(mt5,'release_request',getattr(mt5,'shutdown',lambda:None))()
    @app.post('/v1/scanner-quote')
    def scanner_quote(payload:ScannerQuoteRequest):return scanner_snapshot(payload)
    @app.post('/v1/scanner-check-order')
    def scanner_check(payload:ScannerCheckRequest):return scanner_snapshot(payload,True)
    @app.post('/v1/size-position')
    def sizing(payload:SizingRequest):
        if credential_matches(payload) is not True:return JSONResponse({'success':False,'message':'Account proof unavailable'},status_code=403)
        policy=config.risk_policy
        if policy:payload=payload.model_copy(update={'symbol':policy.symbol_map.get(payload.symbol,payload.symbol)})
        if policy and (payload.max_lots>policy.max_volume or payload.symbol not in {s for symbols in policy.allowed_sources.values() for s in symbols}):
            return JSONResponse({'success':False,'message':'Outside signed sizing policy'},status_code=403)
        with lock:
            try:
                if connected():raise ValueError()
                from lot_sizing import size_lots
                values=payload.model_dump(exclude={'login','server','password'})
                if payload.method=='risk_percent':
                    if policy is None or policy.risk_percent_cap is None or payload.risk_percent is None or payload.risk_percent>policy.risk_percent_cap or policy.cost_reserve_per_lot is None:raise ValueError('Approved risk economics required')
                    values['cost_per_lot']=max(payload.cost_per_lot or 0,policy.cost_reserve_per_lot)
                result=size_lots(mt5,**values)
                return {'success':True,'account_mode':config.account_mode,**result}
            except Exception:return JSONResponse({'success':False,'message':'Sizing unavailable; verify broker constraints, costs and account risk'},status_code=409)
            finally:getattr(mt5,'release_request',getattr(mt5,'shutdown',lambda:None))()
    @app.get('/healthz')
    def health():
        with lock:
            try:
                error=connected()
                return JSONResponse({'success':error is None,'account_mode':config.account_mode,'message':error or 'Verified bound connection'},status_code=503 if error else 200)
            finally:getattr(mt5,'release_request',getattr(mt5,'shutdown',lambda:None))()
    @app.post('/v1/renew-session')
    def renew_session(payload:SessionRenewRequest):
        if credential_matches(payload) is not True:return JSONResponse({'success':False,'code':'ACCOUNT_PROOF_REJECTED'},status_code=403)
        with lock:
            try:return mt5.renew_session(payload.authorization.get_secret_value().encode())
            except Exception:return JSONResponse({'success':False,'code':'SESSION_RENEWAL_REFUSED'},status_code=409)
    @app.post('/v1/account-status')
    def account_status(payload:AccountCheck):
        # Browser authentication is not proof of broker-account ownership.
        proof=credential_matches(payload)
        if proof is None:return JSONResponse({'success':False,'connected':False,'code':'MT5_SESSION_UNAVAILABLE','message':'Private session authorization or credential delivery unavailable'},status_code=503)
        if not proof:
            return JSONResponse({'success':False,'connected':False,'code':'ACCOUNT_PROOF_REJECTED','message':'Account credentials do not match provisioned binding'},status_code=403)
        with lock:
            try:
                error=connected()
                if error:return JSONResponse({'success':False,'connected':False,'code':'MT5_SESSION_UNAVAILABLE','message':'Bound account unavailable'},status_code=503)
                bound();a=mt5.account_info();t=mt5.terminal_info();positions=mt5.positions_get();orders=mt5.orders_get()
                db=journal.open()
                try:holds=db.execute("SELECT count(*) FROM allocations WHERE phase IN ('dispatching','reconciled_hold','external_reduction')").fetchone()[0]+db.execute("SELECT count(*) FROM pending_allocations WHERE phase IN ('dispatching','replacing','held')").fetchone()[0]+int(getattr(mt5,'held',False))
                finally:db.close()
                if a is None or t is None or positions is None or orders is None:raise ValueError('Account snapshot unavailable')
                if a.login!=config.login or a.server!=config.server or a.trade_mode!=(0 if config.account_mode=='demo' else 2):raise ValueError('Account changed')
                expected=ntpath.normcase(ntpath.normpath(ntpath.dirname(config.terminal_path)))
                if not t.connected or any(ntpath.normcase(ntpath.normpath(getattr(t,k,'')))!=expected for k in ('path','data_path')):raise ValueError('Terminal changed')
                stopped=bool(stop_checker())
                return {'observerInterfaceVersion':2,'persistentJournal':True,'absoluteTargets':True,'pendingOrders':True,'success':True,'connected':True,'simulation':False,'account_mode':config.account_mode,'broker':config.broker,'login':config.login,'server':config.server,'role':config.role,'currency':getattr(a,'currency',None),'balance':getattr(a,'balance',None),'equity':getattr(a,'equity',None),'profit':getattr(a,'profit',None),'leverage':getattr(a,'leverage',None),'open_positions':len(positions),'pending_orders':len(orders),'execution_enabled':bool(getattr(mt5,'execution_authorized',True) and config.enabled and config.execution_approved and config.role=='client' and not stopped and holds==0 and getattr(t,'trade_allowed',False) and getattr(a,'trade_allowed',False) and getattr(a,'trade_expert',False) and not getattr(t,'tradeapi_disabled',True)),'emergency_stop_active':stopped,'journal_bound':True,'journal_holds':holds}
            except Exception:
                return JSONResponse({'success':False,'connected':False,'code':'MT5_SESSION_UNAVAILABLE','message':'Account status unavailable; execution unchanged'},status_code=503)
            finally:getattr(mt5,'release_request',getattr(mt5,'shutdown',lambda:None))()
    @app.post('/v1/account-snapshot')
    def account_snapshot(payload:AccountCheck):
        proof=credential_matches(payload)
        if proof is None:return JSONResponse({'success':False,'code':'BROKER_SNAPSHOT_UNAVAILABLE'},status_code=503)
        if not proof:return JSONResponse({'success':False,'code':'ACCOUNT_PROOF_REJECTED'},status_code=403)
        with lock:
            try:
                if connected():raise ValueError()
                from datetime import datetime,timezone,timedelta
                import math
                end=datetime.now(timezone.utc);offset=config.risk_policy.quote_clock_offset_seconds if config.risk_policy else 0
                history_end=end+timedelta(seconds=max(0,offset));start=end+timedelta(seconds=min(0,offset))-timedelta(hours=24)
                fields={
                    'positions':('ticket','identifier','time','time_msc','time_update_msc','type','magic','volume','price_open','price_current','sl','tp','profit','symbol'),
                    'orders':('ticket','time_setup','time_setup_msc','type','state','magic','volume_initial','volume_current','price_open','sl','tp','symbol'),
                    'deals':('ticket','order','time','time_msc','type','entry','magic','position_id','volume','price','profit','commission','swap','symbol'),
                    'historyOrders':('ticket','time_setup','time_setup_msc','time_done','time_done_msc','type','state','magic','position_id','volume_initial','volume_current','price_open','sl','tp','symbol')}
                raw={'positions':mt5.positions_get(),'orders':mt5.orders_get(),'deals':mt5.history_deals_get(start,history_end),'historyOrders':mt5.history_orders_get(start,history_end)}
                data={};truncated={}
                for name,items in raw.items():
                    if items is None or len(items)>100000:raise ValueError()
                    # Cash/credit/commission-only entries have no symbol and do not
                    # describe copied trades. Balance/equity are in account status.
                    if name=='deals':items=[item for item in items if getattr(item,'type',None) in (0,1)]
                    truncated[name]=len(items)>200
                    selected=sorted(items,key=lambda r:int(getattr(r,'ticket',0)),reverse=True)[:200]
                    rows=[]
                    for item in selected:
                        row={}
                        for field in fields[name]:
                            value=getattr(item,field,None)
                            # Preserve actual precision; older brokers/fixtures may omit it.
                            if field.endswith('_msc') and value is None:continue
                            if field=='symbol':
                                if type(value) is not str or not 1<=len(value)<=64 or any(ord(c)<32 for c in value):raise ValueError()
                            elif type(value) not in (int,float) or not math.isfinite(value):raise ValueError()
                            elif field in ('ticket','identifier','position_id','order'):value=str(value) # preserve 64-bit IDs in JS
                            row[field]=value
                        from trade_comment import valid_trade_comment
                        broker_comment=getattr(item,'comment',None)
                        if valid_trade_comment(broker_comment):row['comment']=broker_comment
                        rows.append(row)
                    data[name]=rows
                if stop_checker() is not False:raise ValueError()
                bound();a=mt5.account_info()
                if a.login!=config.login or a.server!=config.server:raise ValueError()
                return dict(success=True,simulation=False,account_mode=config.account_mode,broker=config.broker,login=config.login,server=config.server,role=config.role,
                    observed_at=end.isoformat(),history_from=start.isoformat(),history_through=history_end.isoformat(),history_clock_offset_seconds=offset,truncated=truncated,**data)
            except Exception:return JSONResponse({'success':False,'code':'BROKER_SNAPSHOT_UNAVAILABLE','message':'Bound broker snapshot unavailable; no orders submitted'},status_code=503)
            finally:getattr(mt5,'release_request',getattr(mt5,'shutdown',lambda:None))()
    @app.get('/observer/capabilities')
    def capabilities():
        with lock:
            try:
                error=connected()
                if error:return JSONResponse({'success':False,'message':error},status_code=503)
                try:bound()
                except ValueError:return JSONResponse({'success':False,'message':'Unverified account journal binding'},status_code=503)
                db=journal.open()
                try:holds=db.execute("SELECT count(*) FROM allocations WHERE phase IN ('dispatching','reconciled_hold','external_reduction')").fetchone()[0]+db.execute("SELECT count(*) FROM pending_allocations WHERE phase IN ('dispatching','replacing','held')").fetchone()[0]+int(getattr(mt5,'held',False))
                finally:db.close()
                a=mt5.account_info();t=mt5.terminal_info()
                expected=ntpath.normcase(ntpath.normpath(ntpath.dirname(config.terminal_path)))
                permitted=bool(getattr(mt5,'execution_authorized',True) and a and t and a.login==config.login and a.server==config.server and getattr(a,'trade_mode',None)==(0 if config.account_mode=='demo' else 2) and t.connected and all(ntpath.normcase(ntpath.normpath(getattr(t,k,'')))==expected for k in ('path','data_path')) and getattr(a,'trade_allowed',False) and getattr(a,'trade_expert',False) and getattr(t,'trade_allowed',False) and not getattr(t,'tradeapi_disabled',True) and holds==0 and not stop_checker())
                if not permitted:return JSONResponse({'success':False,'message':'Account safety gates or unresolved holds block execution','execution_enabled':False},status_code=503)
                return {'execution_enabled':True,'emergency_stop_active':False,'journal_holds':0,'version':2,'persistentJournal':True,'absoluteTargets':True,'pendingOrders':True,'simulation':False,'account_mode':config.account_mode,'accountIsolation':'dedicated-prefix','login':config.login,'server':config.server}
            finally:getattr(mt5,'release_request',getattr(mt5,'shutdown',lambda:None))()
    @app.get('/v1/reconciliation/{mapping_id}')
    def reconciliation_preview(mapping_id:int):
        from history_reconcile import reconcile
        with lock:
            try:
                error=connected()
                if error:return JSONResponse({'success':False,'message':'History connection unavailable'},status_code=503)
                return reconcile(mt5,journal,config.model_dump(),mapping_id,record=False)
            except Exception:
                return JSONResponse({'success':False,'message':'History assessment unavailable; no state or orders changed'},status_code=409)
            finally:getattr(mt5,'release_request',getattr(mt5,'shutdown',lambda:None))()
    def dispatch_sync(payload,request,pending=False,verified=False):
        deadline=request.state.execution_deadline
        if verified and credential_matches(payload) is not True:
            return JSONResponse({'success':False,'submission_started':False,'retriable':False,'message':'Account proof rejected'},status_code=403)
        if getattr(mt5,'execution_authorized',True) is not True:return JSONResponse({'success':False,'code':'SESSION_EXECUTION_NOT_AUTHORIZED','retriable':False,'submission_started':False},status_code=503)
        if payload.login!=config.login or payload.server!=config.server:
            return JSONResponse({'success':False,'message':'Account identity mismatch'},status_code=403)
        policy=config.risk_policy
        if policy:
            payload=payload.model_copy(update={'symbol':policy.symbol_map.get(payload.symbol,payload.symbol)})
            if not policy.allowed_sources.get(payload.routingKey or payload.sourceKey) or (not policy.auto_symbol_mapping and not allowed_symbol(payload.symbol,policy.allowed_sources.get(payload.routingKey or payload.sourceKey,[]))):
                return JSONResponse({'success':False,'message':'Source or symbol outside account policy','retriable':False},status_code=403)
            if abs(payload.target)>policy.max_volume or payload.maxVolume>policy.max_volume or payload.maxOpenTrades>policy.max_open_trades or payload.maxDailyDrawdown>policy.max_daily_drawdown or (payload.maxExposureLots if payload.maxExposureLots is not None else payload.maxVolume)>policy.max_exposure_lots:
                return JSONResponse({'success':False,'message':'Request exceeds signed account risk policy','retriable':False},status_code=403)
        if pending and payload.routingKey and payload.typeTime in (2,3) and payload.state=='active':
            if policy is None or payload.routingKey not in policy.pending_expiration_offsets:
                return JSONResponse({'success':False,'message':'Approved source/follower expiration mapping required','submission_started':False,'retriable':False},status_code=403)
            offset=policy.pending_expiration_offsets[payload.routingKey]
            if abs(offset)>86400 or (payload.typeTime==3 and offset and not policy.specified_day_as_datetime):
                return JSONResponse({'success':False,'message':'Specified-day lifetime requires explicit broker mapping','submission_started':False,'retriable':False},status_code=403)
            payload=payload.model_copy(update={'expiration':payload.expiration+offset,'typeTime':2 if payload.typeTime==3 and offset else payload.typeTime})
        lock_started=time.monotonic()
        with lock:
            lock_wait_ms=round((time.monotonic()-lock_started)*1000)
            try:bound()
            except ValueError:return JSONResponse({'success':False,'message':'Unverified account journal binding','retriable':False},status_code=503)
            connected_once=False
            if verified:
                # Same fresh capability/credential gates as the separate probe,
                # held under the execution lock. Never cache across requests.
                error=connected()
                if error:return JSONResponse({'success':False,'submission_started':False,'retriable':error in ('MT5 initialization failed','Broker disconnected'),'message':'Bound connection unavailable before submission'},status_code=503)
                db=journal.open()
                try:holds=db.execute("SELECT count(*) FROM allocations WHERE phase IN ('dispatching','reconciled_hold','external_reduction')").fetchone()[0]+db.execute("SELECT count(*) FROM pending_allocations WHERE phase IN ('dispatching','replacing','held')").fetchone()[0]+int(getattr(mt5,'held',False))
                finally:db.close()
                a=mt5.account_info();t=mt5.terminal_info();positions=mt5.positions_get();orders=mt5.orders_get()
                expected=ntpath.normcase(ntpath.normpath(ntpath.dirname(config.terminal_path)))
                if holds or positions is None or orders is None or not a or not t or (a.login,a.server,getattr(a,'trade_mode',None))!=(config.login,config.server,0 if config.account_mode=='demo' else 2) or not t.connected or any(ntpath.normcase(ntpath.normpath(getattr(t,k,'')))!=expected for k in ('path','data_path')) or not getattr(a,'trade_allowed',False) or not getattr(a,'trade_expert',False) or not getattr(t,'trade_allowed',False) or getattr(t,'tradeapi_disabled',True) or stop_checker():
                    return JSONResponse({'success':False,'submission_started':False,'retriable':False,'message':'Fresh account safety proof unavailable'},status_code=503)
                connected_once=True
            if policy and policy.auto_symbol_mapping:
                error=None if connected_once else connected()
                if error:return JSONResponse({'success':False,'submission_started':False,'message':'Account unavailable for symbol mapping'},status_code=503)
                connected_once=True
                try:payload=payload.model_copy(update={'symbol':resolve_symbol(payload.symbol,[v.name for v in mt5.symbols_get() if allowed_symbol(v.name,policy.allowed_sources[payload.routingKey or payload.sourceKey])])})
                except ValueError as error:return JSONResponse({'success':False,'submission_started':False,'message':str(error)},status_code=409)
            def connect(login,unused_password,server):
                nonlocal connected_once
                if login!=config.login or server!=config.server:return ConnectionFailure('Identity mismatch',False)
                error=None if connected_once else connected()
                connected_once=False
                return ConnectionFailure(error,error in ('MT5 initialization failed','Broker disconnected')) if error else None
            def send(request,symbol):
                # Recheck immediately before EVERY submission, including closes.
                if time.monotonic()>=deadline or stop_checker():return None
                account=mt5.account_info();terminal=mt5.terminal_info()
                if not account or account.login!=config.login or account.server!=config.server or getattr(account,'trade_mode',None)!=(0 if config.account_mode=='demo' else 2):
                    return None
                expected=ntpath.normcase(ntpath.normpath(ntpath.dirname(config.terminal_path)))
                if not terminal or any(ntpath.normcase(ntpath.normpath(getattr(terminal,field,'')))!=expected for field in ('path','data_path')):return None
                if not terminal.connected or not terminal.trade_allowed or not getattr(account,'trade_allowed',False):return None
                # Use the broker-advertised filling mode. Do not resubmit an
                # ambiguous request. 10030 is a definitive rejection, not a fill.
                info=mt5.symbol_info(symbol)
                if request['action']==mt5.TRADE_ACTION_DEAL:
                    try:request['type_filling']=filling_policy(mt5,info)
                    except ValueError:return None
                if hasattr(mt5,'execution_scope'):
                    with mt5.execution_scope(lambda: time.monotonic()<deadline and lease.stream is not None and stop_checker() is False):
                        return mt5.order_send(request)
                return mt5.order_send(request)
            waiver=bool(not pending and config.account_mode=='demo' and getattr(mt5,'demo_daily_drawdown_waiver',False) is True)
            try:result=synchronize_pending(mt5,payload,journal,connect,send,broker_clock_offset=config.risk_policy.quote_clock_offset_seconds if config.risk_policy else 0) if pending else synchronize(mt5,payload,journal,connect,send,**({'demo_daily_drawdown_waiver':True} if waiver else {}))
            except Exception:
                # The journal may already contain a pre-send intent. Never assert
                # no submission or expose SDK/credential exceptions to HTTP/logs.
                result={'success':False,'code':'GUARDED_EXECUTION_REVIEW_REQUIRED','uncertain':True,'retriable':False}
            finally:
                metrics=getattr(mt5,'request_metrics',lambda:{})()
                getattr(mt5,'release_request',getattr(mt5,'shutdown',lambda:None))()
            result.update(simulation=False,account_mode=config.account_mode)
            if waiver:result['demo_daily_drawdown_waiver']=True
            result['execution_metrics']={**metrics,'lock_wait_ms':lock_wait_ms}
            if verified:result['atomic_capabilities']={'version':1,'login':config.login,'server':config.server,'persistentJournal':True,'absoluteTargets':True,'pendingOrders':True}
            return JSONResponse(result,status_code=503 if result.get('retriable') is True else 200)
    @app.post('/observer/sync-position')
    def sync(payload:ObserverSync,request:Request):return dispatch_sync(payload,request)
    @app.post('/observer/sync-pending')
    def pending(payload:PendingSync,request:Request):return dispatch_sync(payload,request,True)
    @app.post('/observer/sync-position-verified')
    def verified_sync(payload:ObserverSync,request:Request):return dispatch_sync(payload,request,verified=True)
    @app.post('/observer/sync-pending-verified')
    def verified_pending(payload:PendingSync,request:Request):return dispatch_sync(payload,request,True,True)
    app.add_middleware(PrivateHttpGuard)
    return app

def _credential_path(name):
    root=os.environ['CREDENTIALS_DIRECTORY']
    if sys.platform=='win32' and root.startswith('/'):root='Z:'+root.replace('/','\\')
    return Path(root)/name

def _read_private(name):
    if not __import__('re').fullmatch(r'(?:account\.json|[a-zA-Z0-9_-]+)',name):raise ValueError('Invalid private selector')
    path=_credential_path(name)
    from windows_simulation_security import Win32Inspector
    Win32Inspector().check(path)
    return path.read_text().rstrip('\r\n')


def from_environment():
    # No SDK or broker credential loading without the new private authorization path.
    try:return from_private_binding(dict(engine='real-sdk-v1',config=json.loads(_read_private('account.json'))))
    except Exception:raise RuntimeError('PRIVATE_WORKER_BOOTSTRAP_UNAVAILABLE') from None


def from_private_binding(binding,*,_credential_reader=None,_sdk_loader=None):
    try:return _from_private_binding(binding,_credential_reader=_credential_reader,_sdk_loader=_sdk_loader)
    except Exception:
        # Pydantic/JSON/private-provider errors can contain input values. Uvicorn
        # startup diagnostics must never echo credential/configuration contents.
        raise RuntimeError('PRIVATE_WORKER_BOOTSTRAP_UNAVAILABLE') from None


def _from_private_binding(binding,*,_credential_reader=None,_sdk_loader=None):
    from real_mt5_adapter import RealMt5Adapter
    if binding.get('engine')!='real-sdk-v1' or set(binding)-{'engine','config','port'}:
        raise RuntimeError('Authorized credential-reference worker bootstrap required')
    if type(binding.get('config')) is not dict or set(binding['config'])-set(DemoAccount.model_fields):
        raise RuntimeError('Private account metadata contains unsupported fields')
    if 'port' in binding and (type(binding['port']) is not int or not 1024<=binding['port']<=65535):
        raise RuntimeError('Private worker port outside allowed range')
    read=_credential_reader or _read_private
    config=DemoAccount(**binding['config'])
    from windows_simulation_security import windows_path
    windows_path(config.terminal_path.replace('/','\\'))
    if _credential_reader is None:
        # Provision privately first; startup never repairs ACLs or adopts an unknown terminal.
        from windows_simulation_security import Win32Inspector
        inspector=Win32Inspector()
        inspector.check(Path(config.terminal_path),private=False)
        inspector.check(Path(config.terminal_path).parent,anchor=True)
        inspector.check(Path(config.journal_path).parent,anchor=True)
        inspector.check(Path(config.journal_path))
    if config.native_stop_mirror and not config.native_stop_directory:
        raise RuntimeError('Native mirror requires an assigned stop directory')
    if config.native_stop_directory:
        windows_path(config.native_stop_directory)
        if config.native_stop_mirror:windows_path(config.native_stop_mirror)
        from execution_gates import native_stop_active
        stop_checker=lambda:native_stop_active(config.native_stop_directory,config.native_stop_mirror)
    else:stop_checker=emergency_stop_active # Preserve existing fixed-path Wine/Linux behavior.
    # Trust inputs come from private operator files, never execution payloads.
    gateway=read('gateway-id');key=bytes.fromhex(read('mt5-session-verifier-key'))
    frame=read('mt5-session-authorization').encode()
    adapter=None
    def password():
        adapter._authorized()
        return read(config.credential_ref)
    options=dict(stop_checker=stop_checker)
    if _sdk_loader is not None:options['sdk_loader']=_sdk_loader
    adapter=RealMt5Adapter(config,gateway,frame,key,password,**options)
    return create_demo_app(config,adapter,password,read('api-token'),stop_checker=stop_checker)


def main():
    import uvicorn
    binding=json.loads(sys.stdin.read())
    app=from_private_binding(binding)
    uvicorn.run(app,host='127.0.0.1',port=int(binding['port']),access_log=False,log_level='warning',server_header=False)

if __name__=='__main__':main()
