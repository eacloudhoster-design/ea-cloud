"""Private routing for independently supervised, credential-bound account workers.
Reuses the existing backend observer contract; no cross-account fallback exists.
"""
import hmac,json,os,time,math,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import urlsplit
from http_guard import PrivateHttpGuard
from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from observer_sync import ObserverSync
from pending_sync import PendingSync
from demo_worker import _credential_path,AccountCheck,SizingRequest,SessionRenewRequest,ScannerQuoteRequest,ScannerCheckRequest

def read_response(response):
    body=response.read(262145)
    if len(body)>262144:raise ValueError('Worker response too large')
    return json.loads(body)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def worker_url(url):
    p=urlsplit(url)
    if p.scheme!='http' or p.hostname!='127.0.0.1' or not p.port or p.path not in ('','/') or p.query or p.fragment or p.username or p.password:
        raise ValueError('Worker must use a dedicated loopback HTTP origin')
    return url.rstrip('/')

def create_dispatch_app(bindings,token,forward=None,registry_loader=None):
    if len(token)<32:raise ValueError('Strong router credential required')
    def validate_bindings(bindings):
        routes={};urls=set();worker_tokens=set()
        for binding in bindings:
            if binding['mode'] not in ('demo','live') or binding['role'] not in ('mentor','client') or binding['broker'] not in ('deriv','exness','justmarkets','xm','rcg','puprime'):
                raise ValueError('Only explicitly bound accounts are routable')
            if type(binding['login']) is not int or binding['login']<=0 or not isinstance(binding['server'],str) or not binding['server'] or binding['server']!=binding['server'].strip():
                raise ValueError('Exact positive account and server binding required')
            if ('owner_kind' in binding)!=('owner_id' in binding) or ('owner_kind' in binding and (binding['owner_kind'] not in ('client','mentor') or type(binding['owner_id']) is not int or binding['owner_id']<=0 or binding['owner_kind']!=binding['role'])):raise ValueError('Invalid authoritative owner binding')
            key=(binding['login'],binding['server']);url=worker_url(binding['url'])
            if key in routes or url in urls or len(binding['token'])<32 or binding['token']==token or binding['token'] in worker_tokens:raise ValueError('Duplicate account/endpoint/credential or invalid credential')
            routes[key]={**binding,'url':url};urls.add(url);worker_tokens.add(binding['token'])
        return routes,urls,worker_tokens
    routes,urls,worker_tokens=validate_bindings(bindings)
    if forward is None:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect)
        def forward(binding,path,payload=None):
            headers={'Authorization':'Bearer '+binding['token'],'Content-Type':'application/json'}
            body=json.dumps(payload).encode() if payload is not None else None
            request=urllib.request.Request(binding['url']+path,data=body,headers=headers)
            try:
                with opener.open(request,timeout=20) as response:
                    data=read_response(response)
                    elapsed=response.headers.get('x-ea-worker-elapsed-ms','')
                    if isinstance(data,dict) and elapsed.isdigit():data['worker_request_elapsed_ms']=int(elapsed)
                    return response.status,data
            except urllib.error.HTTPError as e:
                # Only preserve an explicit no-submission retry assertion from
                # this pinned authenticated worker. Never relay arbitrary text.
                try:data=json.loads(e.read(8193))
                except Exception:data={}
                if e.code==503 and isinstance(data,dict) and data.get('success') is False and data.get('retriable') is True and data.get('submission_started') is False and data.get('uncertain') is not True:
                    return 503,{'success':False,'message':'Bound account unavailable before submission','retriable':True,'submission_started':False}
                return e.code,{'success':False,'message':'Account worker rejected request','retriable':False,**({'code':data['code']} if isinstance(data,dict) and data.get('code') in ('ACCOUNT_PROOF_REJECTED','MT5_SESSION_UNAVAILABLE') else {})}
            except Exception:
                return 503,{'success':False,'message':'Worker response unavailable; reconcile before retry','uncertain':True,'retriable':False}
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    @app.middleware('http')
    async def guard(request:Request,call_next):
        if not hmac.compare_digest(request.headers.get('authorization','').encode(),('Bearer '+token).encode()):
            return JSONResponse({'success':False,'message':'Unauthorized'},status_code=401)
        if registry_loader is not None:
            nonlocal routes,urls,worker_tokens
            try:routes,urls,worker_tokens=validate_bindings(registry_loader())
            except Exception:return JSONResponse({'success':False,'message':'Authoritative routing unavailable','submission_started':False},status_code=503)
        return await call_next(request)
    @app.exception_handler(RequestValidationError)
    async def invalid(request,exc):
        fields=[{'field':'.'.join('credential' if str(v)=='password' else str(v) for v in row.get('loc',())), 'type':row.get('type','invalid')} for row in exc.errors()]
        return JSONResponse({'success':False,'message':'Invalid request','validation':fields},status_code=422)
    @app.get('/healthz')
    def health():return {'status':'ok','service':'isolated-account-router','accounts':len(routes),'standbyAccounts':sum(b.get('standby') is True for b in routes.values()),'ownedAccounts':sum('owner_kind' in b for b in routes.values()),'simulation':False,'execution_readiness_claimed':False}
    @app.get('/observer/assignments')
    def assignments():
        # Protected server roster. Never exposes worker URLs, credentials or owner IDs.
        return {'version':1,'assignments':[{k:b[k] for k in ('login','server','broker','role')} for b in routes.values() if b['role']=='client']}
    @app.get('/observer/receiving-sessions')
    def receiving_sessions():
        # Registration is not readiness. Every dispatch still proves credentials,
        # original ownership, licence, signed policy, SDK identity and stops.
        return {'version':1,'sessions':[{k:b[k] for k in ('login','server','broker','mode','owner_kind','owner_id')} for b in routes.values() if b['role']=='client' and b.get('owner_kind')=='client' and b.get('enrollment_state')=='owned_session' and b.get('standby') is False]}
    @app.get('/observer/workers')
    def workers():
        from concurrent.futures import ThreadPoolExecutor
        def probe(binding):
            try:
                status,data=forward(binding,'/livez')
                return dict(alias=binding.get('alias'),broker=binding['broker'],role=binding['role'],enrollment_state=binding.get('enrollment_state'),http_status=status,process_alive=status==200 and data.get('process_alive') is True,operational_mode=data.get('operational_mode'),sdk_dispatch_permitted=data.get('sdk_dispatch_permitted'),execution_readiness_claimed=False)
            except Exception:return dict(alias=binding.get('alias'),process_alive=False,execution_readiness_claimed=False)
        with ThreadPoolExecutor() as pool:return {'accounts':list(pool.map(probe,routes.values())),'execution_readiness_claimed':False}
    @app.get('/observer/capabilities')
    def capabilities():
        clients=[(key,binding) for key,binding in routes.items() if binding['role']=='client']
        if not clients:return JSONResponse({'success':False,'message':'No receiving workers provisioned'},status_code=503)
        for (login,server),binding in clients:
            status,data=forward(binding,'/observer/capabilities')
            if status!=200 or not isinstance(data,dict) or data.get('simulation') is not False or data.get('account_mode')!=binding['mode'] or data.get('login')!=login or data.get('server')!=server or data.get('version')!=2 or data.get('persistentJournal') is not True or data.get('absoluteTargets') is not True or data.get('execution_enabled') is not True or data.get('emergency_stop_active') is not False or type(data.get('journal_holds')) is not int or data['journal_holds']!=0:
                return JSONResponse({'success':False,'message':'Account workers not ready'},status_code=503)
        return {'service':'ea-cloud-account-router-v1','assignments':[dict(login=login,server=server,broker=binding['broker'],role='client') for (login,server),binding in clients],'version':2,'persistentJournal':True,'absoluteTargets':True,'simulation':False,'account_mode':next(iter({b['mode'] for _,b in clients})) if len({b['mode'] for _,b in clients})==1 else 'mixed','accountIsolation':'dedicated-prefix','execution_enabled':True,'emergency_stop_active':False,'journal_holds':0,'accounts':len(clients),'registeredAccounts':len(routes)}
    @app.post('/connect-mt5')
    @app.post('/observer/account-status')
    def account_status(payload:AccountCheck):
        binding=routes.get((payload.login,payload.server))
        if binding is None:return JSONResponse({'success':False,'connected':False,'code':'ACCOUNT_NOT_ASSIGNED','message':'Account not provisioned'},status_code=403)
        status,data=forward(binding,'/v1/account-status',{'login':payload.login,'server':payload.server,'password':payload.password.get_secret_value()})
        if status!=200 or not isinstance(data,dict) or data.get('success') is not True or data.get('connected') is not True or data.get('simulation') is not False or data.get('account_mode')!=binding['mode'] or data.get('login')!=payload.login or data.get('server')!=payload.server or data.get('broker')!=binding['broker'] or data.get('role')!=binding['role']:
            return JSONResponse({'success':False,'connected':False,'code':data.get('code') if isinstance(data,dict) and data.get('code') in ('ACCOUNT_PROOF_REJECTED','MT5_SESSION_UNAVAILABLE') else 'MT5_SESSION_UNAVAILABLE','message':'Bound account verification unavailable'},status_code=503)
        valid_controls=all(type(data.get(k)) is bool for k in ('execution_enabled','emergency_stop_active')) and data.get('journal_bound') is True and all(type(data.get(k)) is int and data[k]>=0 for k in ('journal_holds','open_positions','pending_orders'))
        if not valid_controls or (data['execution_enabled'] and (data['emergency_stop_active'] or data['journal_holds']>0 or binding['role']!='client')):
            return JSONResponse({'success':False,'connected':False,'message':'Account safety snapshot is unavailable or contradictory'},status_code=503)
        allowed=('success','connected','simulation','account_mode','broker','login','server','role','currency','balance','equity','profit','leverage','open_positions','pending_orders','execution_enabled','emergency_stop_active','journal_bound','journal_holds','observerInterfaceVersion','persistentJournal','absoluteTargets','pendingOrders')
        return {**{key:data[key] for key in allowed if key in data},**({k:binding[k] for k in ('owner_kind','owner_id')} if 'owner_kind' in binding else {})}
    @app.post('/observer/account-capabilities')
    def scoped_capabilities(payload:AccountCheck):
        binding=routes.get((payload.login,payload.server))
        if binding is None or binding['role']!='client' or ('enrollment_state' in binding and binding['enrollment_state']!='owned_session'):return JSONResponse({'success':False,'submission_started':False,'message':'Receiving account not assigned'},status_code=403)
        proof=account_status(payload)
        if not isinstance(proof,dict) or proof.get('execution_enabled') is not True:return JSONResponse({'success':False,'submission_started':False,'message':'Account execution gates are closed'},status_code=503)
        features=('observerInterfaceVersion','persistentJournal','absoluteTargets','pendingOrders')
        if 'observerInterfaceVersion' in proof:
            # New workers provide these interface facts alongside the same fresh
            # credential/identity/permission/stop/journal proof. No cached proof.
            if type(proof.get('observerInterfaceVersion')) is not int or proof['observerInterfaceVersion']!=2 or any(proof.get(k) is not True for k in features[1:]):
                return JSONResponse({'success':False,'submission_started':False,'message':'Scoped worker interface proof unavailable'},status_code=503)
            return dict(service='ea-cloud-account-router-v1',version=2,persistentJournal=True,absoluteTargets=True,simulation=False,account_mode=binding['mode'],execution_enabled=True,emergency_stop_active=False,journal_holds=0,pendingOrders=True,assignments=[dict(login=payload.login,server=payload.server,broker=binding['broker'],role='client')])
        # Compatibility for previously deployed workers without an inline
        # interface marker: retain the original separately verified capabilities call.
        status,data=forward(binding,'/observer/capabilities')
        if status!=200 or type(data) is not dict or data.get('login')!=payload.login or data.get('server')!=payload.server or data.get('account_mode')!=binding['mode'] or data.get('simulation') is not False or data.get('execution_enabled') is not True or data.get('emergency_stop_active') is not False or data.get('journal_holds')!=0 or data.get('persistentJournal') is not True or data.get('absoluteTargets') is not True or data.get('version')!=2:
            return JSONResponse({'success':False,'submission_started':False,'message':'Scoped worker unavailable'},status_code=503)
        return dict(service='ea-cloud-account-router-v1',version=2,persistentJournal=True,absoluteTargets=True,simulation=False,account_mode=binding['mode'],execution_enabled=True,emergency_stop_active=False,journal_holds=0,pendingOrders=data.get('pendingOrders') is True,assignments=[dict(login=payload.login,server=payload.server,broker=binding['broker'],role='client')])
    @app.post('/observer/account-snapshot')
    def account_snapshot(payload:AccountCheck):
        binding=routes.get((payload.login,payload.server))
        if binding is None:return JSONResponse({'success':False,'code':'ACCOUNT_NOT_ASSIGNED'},status_code=403)
        status,data=forward(binding,'/v1/account-snapshot',{'login':payload.login,'server':payload.server,'password':payload.password.get_secret_value()})
        try:
            if status!=200 or data.get('success') is not True or data.get('simulation') is not False or data.get('account_mode')!=binding['mode'] or (data.get('login'),data.get('server'),data.get('broker'),data.get('role'))!=(payload.login,payload.server,binding['broker'],binding['role']):raise ValueError()
            allowed={'comment','time_msc','time_update_msc','time_setup_msc','time_done_msc','ticket','identifier','time','type','magic','volume','price_open','price_current','sl','tp','profit','symbol','time_setup','time_done','state','volume_initial','volume_current','order','entry','position_id','price','commission','swap'}
            out={k:data[k] for k in ('success','simulation','account_mode','login','server','broker','role','observed_at','history_from','truncated')}
            for name in ('positions','orders','deals','historyOrders'):
                rows=data[name]
                if type(rows) is not list or len(rows)>200 or any(type(r) is not dict for r in rows):raise ValueError()
                out[name]=[{k:v for k,v in row.items() if k in allowed} for row in rows]
            return out
        except Exception:return JSONResponse({'success':False,'code':'BROKER_SNAPSHOT_UNAVAILABLE'},status_code=503)
    @app.post('/observer/size-position')
    def sizing(payload:SizingRequest):
        binding=routes.get((payload.login,payload.server))
        if binding is None:return JSONResponse({'success':False,'message':'Account not assigned'},status_code=403)
        body=payload.model_dump(mode='json');body['password']=payload.password.get_secret_value()
        status,data=forward(binding,'/v1/size-position',body)
        import math
        if status!=200 or type(data) is not dict or data.get('success') is not True or data.get('submitted') is not False or data.get('method')!=payload.method or data.get('account_mode')!=binding['mode'] or any(type(data.get(k)) not in (int,float) or not math.isfinite(data[k]) or data[k]<0 for k in ('lots','entry','estimated_margin')):
            return JSONResponse({'success':False,'message':'Bound account sizing unavailable'},status_code=409)
        if data['lots']>payload.max_lots:return JSONResponse({'success':False,'message':'Sizing exceeds request cap'},status_code=409)
        return {k:data[k] for k in ('success','account_mode','lots','entry','estimated_margin','method','submitted')}
    def scanner_read(payload,path):
        binding=routes.get((payload.login,payload.server))
        if binding is None or binding['role']!='client' or binding.get('enrollment_state')!='owned_session':
            return JSONResponse({'success':False,'message':'Authorized client worker required'},status_code=403)
        body=payload.model_dump(mode='json');body['password']=payload.password.get_secret_value()
        status,data=forward(binding,path,body)
        return JSONResponse(data,status_code=status)
    @app.post('/observer/renew-session')
    def renew_session(payload:SessionRenewRequest):
        binding=routes.get((payload.login,payload.server))
        if binding is None or binding.get('enrollment_state')!='owned_session':return JSONResponse({'success':False},status_code=403)
        body=payload.model_dump(mode='json');body['password']=payload.password.get_secret_value();body['authorization']=payload.authorization.get_secret_value()
        status,data=forward(binding,'/v1/renew-session',body)
        return JSONResponse(data,status_code=status)
    @app.post('/observer/scanner-quote')
    def scanner_quote(payload:ScannerQuoteRequest):return scanner_read(payload,'/v1/scanner-quote')
    @app.post('/observer/scanner-check-order')
    def scanner_check(payload:ScannerCheckRequest):return scanner_read(payload,'/v1/scanner-check-order')
    def dispatch_sync(payload,path):
        binding=routes.get((payload.login,payload.server))
        if binding is None or binding['role']!='client' or ('enrollment_state' in binding and binding['enrollment_state']!='owned_session'):return JSONResponse({'success':False,'message':'Client account not provisioned'},status_code=403)
        body=payload.model_dump(mode='json',exclude={'password'})
        atomic=path.endswith('-verified')
        body['password']=payload.password.get_secret_value() if atomic else 'credential-bound-worker'
        started=time.monotonic()
        status,data=forward(binding,path,body)
        if isinstance(data,dict):data['gateway_worker_round_trip_ms']=round((time.monotonic()-started)*1000)
        if atomic and isinstance(data,dict) and data.get('success') is True:
            proof=data.get('atomic_capabilities')
            if not isinstance(proof,dict) or type(proof.get('version')) is not int or proof.get('version')!=1 or (proof.get('login'),proof.get('server'))!=(payload.login,payload.server) or any(proof.get(k) is not True for k in ('persistentJournal','absoluteTargets','pendingOrders')):
                return JSONResponse({'success':False,'message':'Atomic worker proof unavailable; reconcile before retry','uncertain':True,'retriable':False},status_code=503)
        if not isinstance(data,dict) or type(data.get('success')) is not bool or any(k in data and type(data[k]) is not bool for k in ('uncertain','retriable')) or data.get('simulation') is True or (data.get('success') is True and (status!=200 or data.get('simulation') is not False or data.get('account_mode')!=binding['mode'] or data.get('uncertain') is True or data.get('retriable') is True)):
            return JSONResponse({'success':False,'message':'Unexpected worker execution mode','uncertain':True,'retriable':False},status_code=503)
        return JSONResponse(data,status_code=status)
    @app.post('/observer/sync-position')
    def sync(payload:ObserverSync):return dispatch_sync(payload,'/observer/sync-position')
    @app.post('/observer/sync-pending')
    def pending(payload:PendingSync):return dispatch_sync(payload,'/observer/sync-pending')
    @app.post('/observer/sync-position-verified')
    def verified_sync(payload:ObserverSync):return dispatch_sync(payload,'/observer/sync-position-verified')
    @app.post('/observer/sync-pending-verified')
    def verified_pending(payload:PendingSync):return dispatch_sync(payload,'/observer/sync-pending-verified')
    app.add_middleware(PrivateHttpGuard)
    return app

def from_environment():
    if os.environ.get('EA_ENGINE_REGISTRY_FILE'):
        from routing_registry import load,RUNTIME
        if os.environ['EA_ENGINE_REGISTRY_FILE']!=str(RUNTIME):raise ValueError('Unapproved routing path')
        return create_dispatch_app(load(),_credential_path('router-token').read_text().strip(),registry_loader=load)
    config=json.loads(_credential_path('registry.json').read_text())
    bindings=[]
    for binding in config['accounts']:
        name=binding['token_credential']
        if not __import__('re').fullmatch(r'[a-zA-Z0-9_-]+',name):raise ValueError('Invalid credential selector')
        bindings.append({**binding,'token':_credential_path(name).read_text().strip()})
    return create_dispatch_app(bindings,_credential_path('router-token').read_text().strip())
