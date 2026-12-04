"""Independent scanner lane: original confirmed requests, owned SDK, no broadcast.
Never clears stops, creates source trades or enables a client's copying flag.
"""
import hashlib,importlib.util,json,os,subprocess,time
from pathlib import Path

def process(controller,job):
 from demo_worker import DemoAccount,emergency_stop_active
 from session_authority import private_file
 from real_mt5_adapter import verify_session_grant
 ROOT=Path(__file__).resolve().parents[2]
 started=[];lifecycle=None;phase="authorize"
 try:
  if emergency_stop_active():raise ValueError('EMERGENCY_STOP_ACTIVE')
  proof=controller.db('scanner-authorize',id=job['id'])
  phase="account_binding"
  owner=proof['owner'];matches=[]
  for alias in controller.aliases(owner['owner_id']):
   directory=controller.root/alias;cfg=DemoAccount.model_validate_json(private_file(directory/'account.json'))
   if (cfg.login,cfg.server)==(int(proof['login']),proof['server']):matches.append((alias,directory,cfg))
  if len(matches)!=1:raise ValueError('ACCOUNT_OWNERSHIP_REQUIRED')
  alias,directory,cfg=matches[0]
  phase="lifecycle_lock"
  candidate=controller.account_lifecycle(alias);candidate.__enter__();lifecycle=candidate
  if cfg.account_mode=='live' and os.environ.get('EA_BOT_LIVE_EXECUTION_ENABLED')!='1':raise ValueError('LIVE_PRODUCTION_AUTHORIZATION_REQUIRED')
  expected=hashlib.sha256(json.dumps(['scanner-client-v1',owner['owner_id'],str(cfg.login),cfg.server],separators=(',',':')).encode()).hexdigest()
  key=bytes.fromhex(controller.command(['systemd-creds','decrypt','--name=mt5-session-verifier-key',str(directory/'mt5-session-verifier-key.cred'),'-'],timeout=5).stdout.decode().strip())
  gateway=private_file(directory/'gateway-id').decode().strip()
  phase="signed_worker_policy"
  if controller.active('ea-engine-worker@'+alias):
   grant=verify_session_grant(private_file(directory/'mt5-session-authorization'),key,cfg,gateway,int(controller.clock()*1000))
   if grant.scope!='connect-execute-'+cfg.account_mode or cfg.risk_policy is None or expected not in cfg.risk_policy.allowed_sources:raise ValueError('SCANNER_WORKER_POLICY_REQUIRED')
  else:
   spec=importlib.util.spec_from_file_location('scanner_production_policy',ROOT/'infra/provisioning/production-execution-policy.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
   cfg=module.prepare(alias,cfg,owner,directory,key,gateway,controller.clock(),scanner_only=True,deadline=proof['expiresAt'],symbol=proof.get('symbol'))
   started.append(alias)
   controller.command([os.sys.executable,str(ROOT/'infra/provisioning/engine-controller.py'),'start','--alias',alias,'--scope','connect-execute-'+cfg.account_mode,'--seconds',str(max(1,min(600,int(proof['expiresAt']-controller.clock())))),'--confirm-user-controlled-execution'])
  phase="worker_readiness"
  end=min(controller.clock()+45,proof['expiresAt'])
  while not controller.capability(alias):
   if emergency_stop_active() or controller.clock()>=end:raise ValueError('SCANNER_WORKER_UNAVAILABLE')
   time.sleep(.5)
  # Stop or session revocation while the terminal starts cancels this CAS.
  controller.db('scanner-authorize',id=job['id'])
  phase='execution_dispatch'
  controller.db('scanner-execute',id=job['id'])
 except Exception as error:
  if str(error)=='WORKER_SESSION_UNAVAILABLE' and lifecycle is None:return
  import traceback
  safe={'ACCOUNT_OWNERSHIP_REQUIRED','OWNER_SESSION_UNAVAILABLE','ACCOUNT_NOT_CONNECTED','SCANNER_ACCESS_DENIED','SCANNER_WORKER_POLICY_REQUIRED','SCANNER_ORDER_BLOCKED','MT5_QUOTES_UNAVAILABLE','SCANNER_EXECUTION_UNCERTAIN'}
  code=str(error) if str(error) in safe else 'SCANNER_WORKER_UNAVAILABLE'
  evidence={'event':'scanner_execution_blocked','request_id':job['id'],'phase':phase,'code':code,'error_type':type(error).__name__,'frames':[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(error.__traceback__)]}
  print(json.dumps(evidence),flush=True)
  controller.db('scanner-block',id=job['id'],code=code)
 finally:
  try:
   if started:
    decision=controller.db('scanner-cleanup',ownerId=job['owner_id'])
    if decision.get('stopOwnedWorker') is True:controller.stop_accounts(started)
  finally:
   if lifecycle is not None:lifecycle.__exit__(None,None,None)

def cycle(controller):
 if os.environ.get('EA_BOT_EXECUTION_ENABLED')!='1' or os.environ.get('EA_BOT_AUTHORIZATION_MODE')!='authenticated' or os.environ.get('EA_SCANNER_EXECUTION_QUEUE')!='1':return
 for job in controller.db('scanner-poll'):process(controller,job)
