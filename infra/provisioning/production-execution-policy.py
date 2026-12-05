"""Root-only policy derivation from authenticated Start and existing limits.

Native sessions are renewable leases, not one-hour product authorizations.
This module never clears an emergency stop or sends a financial request.
"""
import hashlib, hmac, json, math, os, subprocess, time, urllib.request
from pathlib import Path

def policy_from_owner(config, owner, clock_offset, scanner_only=False):
    from demo_worker import AccountRiskPolicy
    if config.role!='client' or not any((int(v['login']),v['server'])==(config.login,config.server) for v in owner['owned']):
        raise ValueError('ACCOUNT_OWNERSHIP_REQUIRED')
    if config.account_mode=='live' and os.environ.get('EA_BOT_LIVE_EXECUTION_ENABLED')!='1':
        raise ValueError('LIVE_PRODUCTION_AUTHORIZATION_REQUIRED')
    policy,settings=owner['policy'],owner['settings']
    if not scanner_only and (policy.get('enabled') is not True or not owner.get('sources')):
        raise ValueError('VERIFIED_MENTOR_SOURCE_REQUIRED')
    positive=lambda value:float(value) if math.isfinite(float(value)) and float(value)>0 else (_ for _ in ()).throw(ValueError('VALID_CLIENT_RISK_REQUIRED'))
    cap=min(positive(policy['max_lot_size']),positive(settings['maxLotSize']))
    count=min(positive(policy['max_open_trades']),positive(settings['maxOpenTrades']))
    drawdown=min(positive(policy['max_daily_drawdown']),positive(settings['maxDailyDrawdown']))
    symbols=settings.get('symbolFilters')
    if isinstance(symbols,str):
        # The existing client form saves an empty text field for no filter.
        # Treat it exactly like unset/[]; malformed explicit JSON still fails.
        symbols=json.loads(symbols) if symbols.strip() else []
    if symbols is None or symbols==[]:symbols=['*']
    if not isinstance(symbols,list) or not symbols or any(not isinstance(s,str) or not s or len(s)>64 for s in symbols):
        raise ValueError('VALID_CLIENT_SYMBOL_SETTINGS_REQUIRED')
    allowed={}
    for source in ([] if scanner_only else owner['sources']):
        route=hashlib.sha256(json.dumps([owner['mentor_id'],str(source['login']),source['server'],'*'],separators=(',',':')).encode()).hexdigest()
        allowed[route]=symbols
    scanner=hashlib.sha256(json.dumps(['scanner-client-v1',owner['owner_id'],str(config.login),config.server],separators=(',',':')).encode()).hexdigest()
    allowed[scanner]=symbols
    return AccountRiskPolicy(tenant_id='client:'+str(owner['owner_id']),allowed_sources=allowed,
        symbol_map={},auto_symbol_mapping=True,max_volume=cap,max_exposure_lots=positive(policy['max_exposure_lots']),
        max_open_trades=int(count),max_daily_drawdown=drawdown,quote_clock_offset_seconds=clock_offset)

def cold_proof(alias, config, symbol=None):
    """Read the original account's cold bound terminal; never re-login another."""
    host=json.loads((Path('/etc/ea-cloud/engine-accounts')/alias/'host.json').read_text())
    unit=host['readonly_unit']
    if not __import__('re').fullmatch(r'[a-zA-Z0-9@_.-]+\.service',unit):raise ValueError('BOUND_READONLY_UNIT_REQUIRED')
    text=subprocess.check_output(['systemctl','cat',unit],text=True)
    env_paths=[line.split('=',1)[1].replace('%i',alias).strip() for line in text.splitlines() if line.startswith('EnvironmentFile=')]
    token_entries=[line.split('api-token:',1)[1].replace('%i',alias).strip() for line in text.splitlines() if line.startswith(('LoadCredential=api-token:','LoadCredentialEncrypted=api-token:'))]
    if not env_paths or not token_entries:raise ValueError('BOUND_READONLY_CREDENTIALS_REQUIRED')
    env_file,token_file=Path(env_paths[-1]),Path(token_entries[-1])
    encrypted=any(line.startswith('LoadCredentialEncrypted=api-token:') for line in text.splitlines())
    values=dict(line.split('=',1) for line in env_file.read_text().splitlines() if '=' in line and not line.startswith('#'))
    port=int(values['API_PORT'].strip('"\''))
    if not 1024<=port<=65535:raise ValueError('BOUND_READONLY_PORT_REQUIRED')
    token=(subprocess.check_output(['systemd-creds','decrypt','--name=api-token',str(token_file),'-'],stderr=subprocess.DEVNULL) if encrypted else token_file.read_bytes()).decode().strip()
    query=('?'+__import__('urllib.parse',fromlist=['urlencode']).urlencode({'symbol_family':__import__('symbol_resolution').family(symbol)})) if symbol else ''
    request=urllib.request.Request('http://127.0.0.1:'+str(port)+'/v1/read-only-snapshot'+query,headers={'Authorization':'Bearer '+token})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect)
    with opener.open(request,timeout=20) as response:proof=json.load(response)
    account=proof.get('account',{})
    if proof.get('identity_verified') is not True or proof.get('connected') is not True or (account.get('login'),account.get('server'),account.get('mode'))!=(config.login,config.server,config.account_mode):
        raise ValueError('BROKER_IDENTITY_REQUIRED')
    return proof


def cold_clock_offset(alias, config, symbol=None):
    proof=cold_proof(alias,config,symbol)
    tick=proof.get('quote',{}).get('time_msc',0)/1000;now=time.time();offset=round((tick-now)/3600)*3600
    if abs(offset)>86400 or abs(now+offset-tick)>5:raise ValueError('FRESH_BROKER_CLOCK_PROOF_REQUIRED')
    return offset

def prepare(alias, config, owner, directory, key, gateway, now, *, scanner_only=False, deadline=None, symbol=None, active=False):
    from real_mt5_adapter import assignment_digest
    if os.environ.get('EA_BOT_AUTHORIZATION_MODE')!='authenticated':raise ValueError('PRODUCTION_AUTHORIZATION_REQUIRED')
    if not active and (config.enabled or config.execution_approved):raise ValueError('STOPPED_ACCOUNT_REQUIRED')
    offset=config.risk_policy.quote_clock_offset_seconds if config.risk_policy else cold_clock_offset(alias,config,symbol)
    candidate=config.model_copy(update={'risk_policy':policy_from_owner(config,owner,offset,scanner_only=scanner_only),'enabled':False,'execution_approved':False})
    if active and candidate.risk_policy!=config.risk_policy:raise ValueError('POLICY_CHANGE_REQUIRES_HANDOVER')
    cutoff=float(os.environ.get('EA_BOT_AUTHORIZATION_DEADLINE',str(now+3600)))
    seconds=min(3600,int(cutoff-now),int(deadline-now) if deadline is not None else 3600)
    if not math.isfinite(cutoff) or seconds<1:raise ValueError('EXECUTION_AUTHORIZATION_EXPIRED')
    message=dict(protocol='ea-bot-execution-approval-v1',account_mode=config.account_mode,
        live_execution_confirmed=config.account_mode=='live',confirmed=True,owner_id=owner['owner_id'],mentor_id=owner['mentor_id'],
        assignment_digest=assignment_digest(candidate,gateway),issued_at=now,expires_at=now+seconds,max_session_seconds=seconds,
        authorization_origin='authenticated-scanner-execute' if scanner_only else 'authenticated-client-start')
    mac=hmac.new(key,b'ea-bot-execution-approval\0'+json.dumps(message,sort_keys=True,separators=(',',':'),allow_nan=False).encode(),hashlib.sha256).hexdigest()
    from importlib.util import spec_from_file_location,module_from_spec
    spec=spec_from_file_location('production_enrollment',Path(__file__).with_name('engine-enrollment.py'));module=module_from_spec(spec);spec.loader.exec_module(module)
    if not active:module.atomic(directory/'account.json',candidate.model_dump())
    module.atomic(directory/'bot-execution-approval.json',dict(message=message,mac=mac))
    return candidate
