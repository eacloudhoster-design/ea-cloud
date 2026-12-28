#!/usr/bin/env python3
"""Consume original authenticated, mode-bound execution intents. Never clears stops or sends orders."""
from contextlib import contextmanager,ExitStack
import argparse,hashlib,hmac,json,os,subprocess,sys,time,fcntl,urllib.request,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'vps-mt5-service'))
from session_authority import private_file
from demo_worker import DemoAccount,emergency_stop_active
from real_mt5_adapter import assignment_digest,verify_session_grant

class Held(Exception):pass

def approved_seconds(config,owner,frame,key,gateway,now=None):
 now=time.time() if now is None else now;m=frame['message']
 canonical=json.dumps(m,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
 protocol=m.get('protocol');generic=protocol=='ea-bot-execution-approval-v1'
 domain=b'ea-bot-execution-approval\0' if generic else b'ea-bot-demo-approval\0'
 digest=hmac.new(key,domain+canonical,hashlib.sha256).hexdigest()
 mode_ok=(m.get('account_mode')==config.account_mode and (config.account_mode!='live' or m.get('live_execution_confirmed') is True)) if generic else protocol=='ea-bot-demo-approval-v1' and config.account_mode=='demo'
 disabled=config.model_copy(update={'enabled':False,'execution_approved':False})
 if not hmac.compare_digest(frame['mac'],digest) or not mode_ok or m.get('confirmed') is not True or m.get('owner_id')!=owner or config.role!='client' or config.risk_policy is None or config.risk_policy.tenant_id!='client:'+str(owner) or m.get('assignment_digest')!=assignment_digest(disabled,gateway):raise Held('DEMO_APPROVAL_REQUIRED')
 if type(m.get('demo_daily_drawdown_waiver',False)) is not bool or m.get('demo_daily_drawdown_waiver',False) and (not generic or config.account_mode!='demo'):raise Held('DEMO_APPROVAL_REQUIRED')
 duration=m.get('max_session_seconds');expires=m.get('expires_at');issued=m.get('issued_at')
 if type(duration) is not int or not 1<=duration<=3600 or type(expires) not in (int,float) or type(issued) not in (int,float) or not issued<=now<expires or expires-issued>3600:raise Held('DEMO_APPROVAL_REQUIRED')
 return min(duration,int(expires-now))

class Controller:
 def __init__(self,helper,*,run=subprocess.run,clock=time.time,account_root=Path('/etc/ea-cloud/engine-accounts'),diagnostic_root=Path('/var/lib/ea-cloud/validation'),command_lock_root=Path('/run/ea-bot-commands')):self.helper,self.run,self.clock,self.root,self.diagnostics,self.command_locks=helper,run,clock,account_root,diagnostic_root,command_lock_root
 def timed(self,label,operation):
  started=time.monotonic()
  try:return operation()
  finally:
   job=getattr(self,'trace_job',None)
   if job:
    event=dict(event='bot_activation_stage',command_id=job['id'],owner_id=job['owner_id'],stage=label,duration_ms=round((time.monotonic()-started)*1000,3),observed_at=time.time())
    print(json.dumps(event),flush=True)
    try:
     path=self.diagnostics/('activation-'+hashlib.sha256(str(job['id']).encode()).hexdigest()[:24]+'.ndjson');fd=os.open(path,os.O_CREAT|os.O_APPEND|os.O_WRONLY|os.O_NOFOLLOW,0o600)
     with os.fdopen(fd,'w') as f:
      if os.fstat(f.fileno()).st_size<131072:f.write(json.dumps(event)+'\n')
    except OSError:pass
 def db(self,action,**fields):return self.timed('database:'+action,lambda:self._db(action,**fields))
 def _db(self,action,**fields):
  timeout=600 if action=='scanner-execute' else 25
  if self.helper.name=='bot-session-host-stream.mjs' and self.run is subprocess.run:
   import atexit,select
   if not hasattr(self,'rpc'):
    self.rpc=subprocess.Popen(['node',str(self.helper)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
    def close(rpc=self.rpc):
     if rpc.poll() is not None:return
     rpc.stdin.close()
     try:rpc.wait(timeout=5)
     except subprocess.TimeoutExpired:rpc.kill();rpc.wait()
    atexit.register(close)
   self.rpc.stdin.write(json.dumps(dict(action=action,**fields))+'\n');self.rpc.stdin.flush()
   if not select.select([self.rpc.stdout],[],[],timeout)[0]:
    self.rpc.kill();self.rpc.wait();del self.rpc;raise Held('EXECUTION_RECOVERY_REQUIRED')
   d=json.loads(self.rpc.stdout.readline());r=type('Result',(),{'returncode':0})()
  else:
   r=self.run(['node',str(self.helper)],input=json.dumps(dict(action=action,**fields)).encode(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=timeout,check=False);d=json.loads(r.stdout)
  if isinstance(d,dict) and d.get('error'):raise Held(d['error'] if d['error'] in ('OWNER_SESSION_UNAVAILABLE','OWNER_ENTITLEMENT_UNAVAILABLE','MENTOR_ALLOCATION_REQUIRED','ACCOUNT_NOT_CONNECTED','ACCOUNT_OWNERSHIP_REQUIRED','SCANNER_ACCESS_DENIED','SCANNER_WORKER_POLICY_REQUIRED','SCANNER_ORDER_BLOCKED','MT5_QUOTES_UNAVAILABLE') else 'EXECUTION_RECOVERY_REQUIRED')
  if r.returncode:raise Held('EXECUTION_RECOVERY_REQUIRED')
  return d
 def approval(self,directory):
  generic=directory/'bot-execution-approval.json'
  return generic if generic.exists() else directory/'bot-demo-approval.json'
 def latest(self,job):return self.db('latest',id=job['id'],ownerId=job['owner_id'])['latest']
 def command(self,args,timeout=120,**kwargs):return self.timed('host:'+Path(args[0]).name+(':'+str(args[1])+':'+str(args[2]) if args[0]=='systemctl' and len(args)>2 else ':'+Path(args[1]).name if len(args)>1 else ''),lambda:self.run(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=timeout,**kwargs))
 def copy_permit(self,args,timeout=120):
  if os.environ.get('EA_COPY_LIVE_PERMIT')=='1' and os.environ.get('EA_BOT_AUTHORIZATION_MODE')=='authenticated':
   proof=self.db('copy-owners')
   return self.command(args+['--ownership-stdin'],timeout=timeout,input=json.dumps(proof,separators=(',',':')).encode())
  return self.command(args,timeout=timeout)
 def active(self,unit):return self.run(['systemctl','is-active','--quiet',unit],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5).returncode==0
 def aliases(self,owner):
  import sqlite3
  with sqlite3.connect('file:/var/lib/ea-cloud/engine-enrollment/enrollments.sqlite3?mode=ro',uri=True) as c:return [a for (a,) in c.execute("SELECT alias FROM accounts WHERE owner_kind='client' AND owner_id=?",[owner])]
 def stop_accounts(self,aliases):
  if any(not re.fullmatch('[a-z][a-z0-9-]{0,47}',a) for a in aliases):raise Held('OWNED_ACCOUNT_BINDING_REQUIRED')
  # Revoke every selected owner's SDK process before a shared enrollment lock
  # or read-only terminal restoration can delay bookkeeping. Never stop peers.
  if aliases:self.command(['systemctl','stop',*['ea-engine-worker@'+a+'.service' for a in aliases]],timeout=30)
  for alias in aliases:self.command([sys.executable,str(ROOT/'infra/provisioning/engine-controller.py'),'stop','--alias',alias])
 def quiesce_if_empty(self):
  registry=json.loads(private_file(Path('/etc/ea-cloud/engine-router/registry.json')))
  if any(r.get('role')=='client' and r.get('standby') is False and r.get('enrollment_state')=='owned_session' for r in registry['accounts']):return
  if os.environ.get('EA_COPY_LIVE_PERMIT')=='1':
   import importlib.util
   spec=importlib.util.spec_from_file_location('copy_idle_authority',ROOT/'infra/linux/copy-session-authority.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.retire_when_idle();return
  elif self.active('ea-copy-engine'):self.command(['systemctl','stop','ea-copy-engine'],timeout=80)
  permit=Path('/etc/ea-cloud/copy-engine/authorization.json')
  if permit.exists():permit.rename(permit.with_name('retired-'+str(time.time_ns())+'.json'))
 def finish(self,job,state,aliases,code=None,expires=None):
  result=self.db('finish',id=job['id'],ownerId=job['owner_id'],state=state,aliases=aliases,errorCode=code,expiresAt=expires)
  print(json.dumps(dict(event='bot_execution_transition',command_id=job['id'],state=state if result['applied'] else 'superseded',error_code=code,accounts=len(aliases))),flush=True)
  return result
 @contextmanager
 def account_lifecycle(self,alias):
  if not re.fullmatch('[a-z][a-z0-9-]{0,47}',alias):raise Held('OWNED_ACCOUNT_BINDING_REQUIRED')
  self.command_locks.mkdir(parents=True,exist_ok=True,mode=0o700)
  fd=os.open(self.command_locks/('account-'+alias+'.lock'),os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
  with os.fdopen(fd,'r+') as stream:
   try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:raise Held('WORKER_SESSION_UNAVAILABLE') from None
   yield
 def process(self,job):
  # Start/watch and independent Stop consumers share an OS-released command
  # lock. A crashed consumer is recoverable immediately without a timed lease.
  self.command_locks.mkdir(parents=True,exist_ok=True,mode=0o700)
  path=self.command_locks/(hashlib.sha256(str(job['id']).encode()).hexdigest()+'.lock')
  fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
  with os.fdopen(fd,'r+') as stream:
   try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:return
   # A cached claimed job may have finished or been superseded while waiting.
   if job['state']=='claimed' and not any(j['id']==job['id'] for j in self.db('poll')):return
   if job['action']=='stop':return self._process(job)
   if job['state']=='pending' and os.environ.get('EA_BOT_AUTHORIZATION_MODE')=='authenticated' and not self.aliases(job['owner_id']):
    # A fresh connection can beat the periodic ownership publisher. Wake the
    # existing verifier before claiming; it cannot grant execution or clear holds.
    # Enrollment is a single host-wide publisher. Waiting for its oneshot
    # here stalls unrelated owners and lease checks in the same cycle.
    now=time.monotonic()
    if now>=getattr(self,'next_enrollment_wake',0):
     self.next_enrollment_wake=now+15
     try:
      self.command(['systemctl','start','ea-engine-enrollment.service','--no-block'],timeout=5)
     except (subprocess.SubprocessError,OSError) as exc:
      print(json.dumps(dict(event='bot_enrollment_wake_failed',error_type=type(exc).__name__)),flush=True)
     else:
      print(json.dumps(dict(event='bot_waiting_for_ownership',command_id=job['id'])),flush=True)
    # The next poll must re-read both the durable intent and the binding.
    return
   with ExitStack() as locks:
    try:
     for alias in sorted(self.aliases(job['owner_id'])):locks.enter_context(self.account_lifecycle(alias))
    except Held:return # Leave an unclaimed Start queued behind an active scanner.
    return self._process(job)
 def _process(self,job):
  self.trace_job=job
  try:return self.timed('controller_total',lambda:self._process_inner(job))
  finally:self.trace_job=None
 def _process_inner(self,job):
  aliases=self.aliases(job['owner_id']);started=[];previous_expiry=None
  if job['state']=='claimed':
   self.stop_accounts(aliases);self.quiesce_if_empty()
   self.finish(job,'stopped' if job['action']=='stop' else 'held',aliases,None if job['action']=='stop' else 'EXECUTION_RECOVERY_REQUIRED');return
  if not self.db('claim',id=job['id'],ownerId=job['owner_id'])['claimed']:return
  if job['action']=='stop':self.stop_accounts(aliases);self.quiesce_if_empty();self.finish(job,'stopped',aliases);return
  try:
   if os.environ.get('EA_BOT_EXECUTION_ENABLED')!='1':raise Held('DEMO_APPROVAL_REQUIRED')
   owner=self.db('authorize',id=job['id'],ownerId=job['owner_id']);approved=[]
   if os.environ.get('EA_BOT_AUTHORIZATION_MODE')=='authenticated':
    for alias in aliases:
     d=self.root/alias;approval=self.approval(d)
     if self.active('ea-engine-worker@'+alias) and approval.exists() and json.loads(private_file(approval))['message'].get('authorization_origin')=='authenticated-scanner-execute':self.stop_accounts([alias])
   if os.environ.get('EA_BOT_AUTHORIZATION_MODE')=='authenticated':
    import importlib.util
    spec=importlib.util.spec_from_file_location('cloud_source_installer',Path(__file__).with_name('cloud-source-installer.py'));module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.install(self,job,owner)
   for alias in aliases:
    d=self.root/alias;cfg=DemoAccount.model_validate_json(private_file(d/'account.json'))
    if not any((int(r['login']),r['server'])==(cfg.login,cfg.server) for r in owner['owned']):continue
    approval=self.approval(d)
    if not approval.exists() and os.environ.get('EA_BOT_AUTHORIZATION_MODE')!='authenticated':continue
    encrypted=private_file(d/'mt5-session-verifier-key.cred')
    key=bytes.fromhex(self.run(['systemd-creds','decrypt','--name=mt5-session-verifier-key','-','-'],input=encrypted,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=5).stdout.decode().strip())
    if os.environ.get('EA_BOT_AUTHORIZATION_MODE')=='authenticated' and not self.active('ea-engine-worker@'+alias):
     import importlib.util
     spec=importlib.util.spec_from_file_location('production_policy',Path(__file__).with_name('production-execution-policy.py'));module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
     cfg=module.prepare(alias,cfg,owner,d,key,private_file(d/'gateway-id').decode().strip(),self.clock())
    seconds=approved_seconds(cfg,job['owner_id'],json.loads(private_file(approval)),key,private_file(d/'gateway-id').decode().strip(),self.clock())
    frame=json.loads(private_file(approval))
    waiver=frame['message'].get('demo_daily_drawdown_waiver',False)
    if frame['message'].get('mentor_id')!=owner['mentor_id']:raise Held('DEMO_APPROVAL_REQUIRED')
    active=self.active('ea-engine-worker@'+alias)
    if active:
     frame=private_file(d/'mt5-session-authorization');verify_session_grant(frame,key,cfg,private_file(d/'gateway-id').decode().strip(),int(self.clock()*1000))
     message=json.loads(frame)['message']
     if message.get('demo_daily_drawdown_waiver',False)!=waiver:raise Held('DEMO_APPROVAL_REQUIRED')
     if message['scope']!='connect-execute-'+cfg.account_mode:raise Held('DEMO_APPROVAL_REQUIRED')
     seconds=min(seconds,int(message['expires_ms']/1000-self.clock()))
    if seconds>0:approved.append((alias,cfg,seconds,active,waiver))
   if not approved:raise Held('DEMO_APPROVAL_REQUIRED')
   if emergency_stop_active():raise Held('EMERGENCY_STOP_ACTIVE')
   # Never restart a consumer until its in-flight database work has drained.
   if self.active('ea-copy-engine') and os.environ.get('EA_COPY_LIVE_PERMIT')!='1':
    previous_expiry=json.loads(private_file(Path('/etc/ea-cloud/copy-engine/authorization.json')))['expires_at']
    self.command(['systemctl','stop','ea-copy-engine'],timeout=80)
    result=self.command(['systemctl','show','ea-copy-engine','-p','Result','--value']).stdout.decode().strip()
    if result!='success':raise Held('EXECUTION_RECOVERY_REQUIRED')
   expiry=self.clock()+min(a[2] for a in approved)
   for alias,cfg,seconds,active,waiver in approved:
    fresh=self.db('authorize',id=job['id'],ownerId=job['owner_id'])
    if fresh['mentor_id']!=owner['mentor_id']:raise Held('DEMO_APPROVAL_REQUIRED')
    if active:continue
    started.append(alias)
    args=[sys.executable,str(ROOT/'infra/provisioning/engine-controller.py'),'start','--alias',alias,'--scope','connect-execute-'+cfg.account_mode,'--seconds',str(seconds),'--confirm-user-controlled-execution']+(['--demo-daily-drawdown-waiver'] if waiver else [])
    if os.environ.get('EA_COPY_LIVE_PERMIT')=='1' and os.environ.get('EA_BOT_AUTHORIZATION_MODE')=='authenticated':
     # Forward this just-read root snapshot, not cached authority. The CLI still
     # validates original enrollment, scope, signed grants and bound permissions.
     packet=dict(protocol='ea-fresh-start-owner-v1',observed_at=self.clock(),owner_kind='client',owner_id=fresh['owner_id'],owned=[dict(login=int(a['login']),server=a['server']) for a in fresh['owned']])
     self.command(args+['--owner-proof-stdin'],input=json.dumps(packet,separators=(',',':')).encode())
    else:self.command(args)
    # Official worker SDK/capability proof; the issuer performs no order request.
   if not self.latest(job):raise Held('SESSION_SUPERSEDED')
   # Warm a newly started SDK before paying for the global ownership export.
   # Otherwise its first capability read may only initialize IPC, causing a
   # whole permit issuance/DB connection to fail and be repeated unnecessarily.
   if os.environ.get('EA_COPY_LIVE_PERMIT')=='1' and started:
    ready_until=self.clock()+20;next_intent_check=self.clock()
    def wait_sdk():
     nonlocal next_intent_check
     while not all(self.capability(alias) for alias in started):
      now=self.clock()
      if now>=ready_until:raise Held('WORKER_SESSION_UNAVAILABLE')
      if now>=next_intent_check:
       if not self.latest(job):raise Held('SESSION_SUPERSEDED')
       next_intent_check=now+1
      time.sleep(.15)
    self.timed('sdk_readiness',wait_sdk)
   # The per-account fresh proof above already fences this intent.
   end=self.clock()+45
   while True:
    if not self.latest(job):raise Held('SESSION_SUPERSEDED')
    try:
     if os.environ.get('EA_COPY_LIVE_PERMIT')!='1' and not all(self.capability(a[0]) for a in approved):raise Held('WORKER_SESSION_UNAVAILABLE')
     self.copy_permit([sys.executable,str(ROOT/'infra/linux/copy-session-authority.py'),'--seconds',str(max(1,int(expiry-self.clock()))),'--expires-at',str(expiry),'--confirm-user-controlled-execution']+[part for _,cfg,_,_,_ in approved for part in ['--require-identity',hashlib.sha256(json.dumps([cfg.login,cfg.server],separators=(',',':')).encode()).hexdigest()]],timeout=30);break
    except (subprocess.SubprocessError,Held,OSError):
     if self.clock()>=end or self.clock()>=expiry:raise Held('WORKER_SESSION_UNAVAILABLE')
     time.sleep(1)
   if not self.latest(job):raise Held('SESSION_SUPERSEDED')
   # activate-source and finish revalidate/fence before Running is published.
   self.command(['systemctl','start','ea-copy-engine'])
   if not self.active('ea-copy-engine'):raise Held('WORKER_SESSION_UNAVAILABLE')
   if os.environ.get('EA_BOT_AUTHORIZATION_MODE')=='authenticated':self.db('activate-source',id=job['id'],ownerId=job['owner_id'])
   if not self.finish(job,'active',[a[0] for a in approved],expires=expiry)['applied']:
    self.stop_accounts(started)
  except Exception as exc:
   import traceback
   evidence={'observed_at':self.clock(),'error_type':type(exc).__name__,'frames':[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(exc.__traceback__)]}
   if isinstance(exc,subprocess.CalledProcessError):evidence.update(returncode=exc.returncode,command=Path(exc.cmd[0]).name)
   try:
    fd=os.open(self.diagnostics/'bot-controller-last-error.json',os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as stream:json.dump(evidence,stream)
   except OSError:pass
   self.stop_accounts(aliases)
   if previous_expiry and previous_expiry>self.clock()+1:
    try:
     self.copy_permit([sys.executable,str(ROOT/'infra/linux/copy-session-authority.py'),'--seconds',str(int(previous_expiry-self.clock())),'--expires-at',str(previous_expiry),'--confirm-user-controlled-execution'],timeout=120)
     self.command(['systemctl','start','ea-copy-engine'])
    except subprocess.SubprocessError:pass # No eligible peer or a hold: do not renew/retry orders.
   code=str(exc) if isinstance(exc,Held) else 'WORKER_SESSION_UNAVAILABLE'
   self.finish(job,'blocked',aliases,code)
 def capability(self,alias):
  cfg=DemoAccount.model_validate_json(private_file(self.root/alias/'account.json'))
  password=self.command(['systemd-creds','decrypt','--name=broker-password',str(self.root/alias/'broker-password.cred'),'-'],timeout=5).stdout.decode().rstrip('\r\n')
  token=private_file(Path('/etc/ea-cloud/engine-router/router-token')).decode().strip()
  payload=dict(login=cfg.login,server=cfg.server,password=password)
  req=urllib.request.Request('http://127.0.0.1:8004/observer/account-capabilities',data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
  opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
  try:
   with opener.open(req,timeout=15) as r:d=json.load(r)
  except urllib.error.HTTPError as error:
   if error.code!=503:raise
   # Scoped capability intentionally fails closed. Inspect the authenticated
   # read-only status to distinguish a durable hold from temporary readiness.
   status=urllib.request.Request('http://127.0.0.1:8004/observer/account-status',data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
   try:
    with opener.open(status,timeout=15) as r:proof=json.load(r)
   except (urllib.error.URLError,TimeoutError):return False
   if type(proof.get('journal_holds')) is int and proof['journal_holds']>0:raise Held('EXECUTION_RECOVERY_REQUIRED')
   return False
  return d.get('execution_enabled') is True and d.get('simulation') is False and d.get('account_mode')==cfg.account_mode and d.get('emergency_stop_active') is False and d.get('journal_holds')==0
 def renew_active(self,row,proof):
  if os.environ.get('EA_BOT_EXECUTION_ENABLED')!='1' or emergency_stop_active() or not self.latest(dict(id=row['command_id'],owner_id=row['owner_id'])):raise Held('EXECUTION_RECOVERY_REQUIRED')
  from session_authority import make_grant
  import importlib.util
  spec=importlib.util.spec_from_file_location('production_policy',Path(__file__).with_name('production-execution-policy.py'));module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
  expiry=[]
  for alias in row['aliases']:
   d=self.root/alias;cfg=DemoAccount.model_validate_json(private_file(d/'account.json'))
   key=bytes.fromhex(self.command(['systemd-creds','decrypt','--name=mt5-session-verifier-key',str(d/'mt5-session-verifier-key.cred'),'-'],timeout=5).stdout.decode().strip())
   gateway=private_file(d/'gateway-id').decode().strip()
   module.prepare(alias,cfg,proof,d,key,gateway,self.clock(),active=True)
   seconds=approved_seconds(cfg,row['owner_id'],json.loads(private_file(self.approval(d))),key,gateway,self.clock())
   frame=make_grant(cfg,gateway,key,'connect-execute-'+cfg.account_mode,seconds)
   password=self.command(['systemd-creds','decrypt','--name=broker-password',str(d/'broker-password.cred'),'-'],timeout=5).stdout.decode().rstrip('\r\n')
   token=private_file(Path('/etc/ea-cloud/engine-router/router-token')).decode().strip()
   req=urllib.request.Request('http://127.0.0.1:8004/observer/renew-session',data=json.dumps(dict(login=cfg.login,server=cfg.server,password=password,authorization=frame.decode())).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
   with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=20) as response:result=json.load(response)
   if result.get('renewed') is not True:raise Held('EXECUTION_RECOVERY_REQUIRED')
   # Preserve the signed grant for crash recovery and the copier permit issuer.
   for target in (d/('issued-'+__import__('secrets').token_hex(16)+'.json'),d/'mt5-session-authorization'):
    temp=target.with_name('.renew-'+__import__('secrets').token_hex(16));fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(frame);stream.flush();os.fsync(stream.fileno())
    os.replace(temp,target)
   expiry.append(result['expires_ms']/1000)
  self.refresh_renewed_consumer(row,expiry)
  self.finish(dict(id=row['command_id'],owner_id=row['owner_id']),'active',row['aliases'],expires=min(expiry))
 def refresh_renewed_consumer(self,row,expiry):
  try:
   self.copy_permit([sys.executable,str(ROOT/'infra/linux/copy-session-authority.py'),'--seconds',str(max(1,int(min(expiry)-self.clock()))),'--confirm-user-controlled-execution'],timeout=120)
   self.command(['systemctl','start' if os.environ.get('EA_COPY_LIVE_PERMIT')=='1' else 'restart','ea-copy-engine'])
  except (subprocess.SubprocessError,OSError):raise Held('WORKER_SESSION_UNAVAILABLE') from None
  if not self.latest(dict(id=row['command_id'],owner_id=row['owner_id'])):raise Held('SESSION_SUPERSEDED')
  if not self.active('ea-copy-engine'):raise Held('WORKER_SESSION_UNAVAILABLE')
 def refresh_copy_permit(self,row):
  if os.environ.get('EA_BOT_AUTHORIZATION_MODE')!='authenticated':return False
  # Refresh only the shared consumer permit from EXISTING signed SDK leases.
  # A stopped/expired peer must not expire another client's still-valid bot.
  self.db('validate-active',id=row['command_id'],ownerId=row['owner_id'])
  deadline=min(float(row['expires_at']),float(os.environ.get('EA_BOT_AUTHORIZATION_DEADLINE','inf')))
  seconds=min(3600,int(deadline-self.clock()))
  if seconds<1:raise Held('EXECUTION_RECOVERY_REQUIRED')
  self.copy_permit([sys.executable,str(ROOT/'infra/linux/copy-session-authority.py'),'--seconds',str(seconds),'--expires-at',str(deadline),'--confirm-user-controlled-execution'],timeout=120)
  return True
 def recover_consumer(self,row,aliases):
  # Reuse ONLY existing unexpired grants and permit; never provision, enable
  # terminal permissions, clear stops or issue/renew SDK authorization here.
  if os.environ.get('EA_BOT_EXECUTION_ENABLED')!='1' or emergency_stop_active() or not self.latest(dict(id=row['command_id'],owner_id=row['owner_id'])):raise Held('EXECUTION_RECOVERY_REQUIRED')
  refreshed=self.refresh_copy_permit(row)
  now=self.clock();permit=json.loads(private_file(Path('/etc/ea-cloud/copy-engine/authorization.json')))
  if permit.get('protocol')!='ea-copy-session-v1' or permit.get('confirmed') is not True or not permit['issued_at']<=now<permit['expires_at'] or permit['expires_at']-permit['issued_at']>3600:raise Held('EXECUTION_RECOVERY_REQUIRED')
  for alias in aliases:
   d=self.root/alias;cfg=DemoAccount.model_validate_json(private_file(d/'account.json'))
   key=bytes.fromhex(self.command(['systemd-creds','decrypt','--name=mt5-session-verifier-key',str(d/'mt5-session-verifier-key.cred'),'-'],timeout=5).stdout.decode().strip());gateway=private_file(d/'gateway-id').decode().strip()
   approval=json.loads(private_file(self.approval(d)));remaining=approved_seconds(cfg,row['owner_id'],approval,key,gateway,now)
   grant=verify_session_grant(private_file(d/'mt5-session-authorization'),key,cfg,gateway,int(now*1000))
   if getattr(grant,'demo_daily_drawdown_waiver',False)!=approval['message'].get('demo_daily_drawdown_waiver',False):raise Held('EXECUTION_RECOVERY_REQUIRED')
   if grant.scope!='connect-execute-'+cfg.account_mode or permit['expires_at']>min(grant.expires_ms/1000,approval['message']['expires_at'],float(row['expires_at'])) or remaining<=0:raise Held('EXECUTION_RECOVERY_REQUIRED')
   if not any((a.get('login'),a.get('server'),a.get('owner_id'))==(cfg.login,cfg.server,row['owner_id']) for a in permit.get('accounts',[])):raise Held('EXECUTION_RECOVERY_REQUIRED')
  if not all(self.capability(a) for a in aliases):raise Held('WORKER_SESSION_UNAVAILABLE')
  if not self.latest(dict(id=row['command_id'],owner_id=row['owner_id'])):raise Held('SESSION_SUPERSEDED')
  self.command(['systemctl','start','ea-copy-engine'],timeout=80)
  if not self.latest(dict(id=row['command_id'],owner_id=row['owner_id'])):raise Held('SESSION_SUPERSEDED')
  if not self.active('ea-copy-engine'):raise Held('EXECUTION_RECOVERY_REQUIRED')
  print(json.dumps({'event':'authorized_copier_recovered','owner_id':row['owner_id'],'command_id':row['command_id'],'sdk_grants_issued':0,'permit_extended':refreshed}),flush=True)
 def stop_cycle(self):
  # Independent warm Stop consumer: never watches, provisions or starts workers.
  for job in self.db('poll'):
   if job['action']=='stop':self.process(job)
 def source_ready(self,owner):
  if 'sourceObservers' not in owner:return True # Legacy bridge compatibility only.
  return any(row.get('revoked_at') is None and row.get('copy_enabled') is True and row.get('history_healthy') is True and row.get('last_heartbeat_at') and -5<=self.clock()-__import__('datetime').datetime.fromisoformat(row['last_heartbeat_at'].replace('Z','+00:00')).timestamp()<30 for row in owner['sourceObservers'])
 def readiness_cycle(self):
  # Readiness only: cannot provision, start/stop workers, issue grants or clear holds.
  if os.environ.get('EA_BOT_AUTHORIZATION_MODE')!='authenticated' or emergency_stop_active() or not self.active('ea-copy-engine'):return
  permit=json.loads(private_file(Path('/etc/ea-cloud/copy-engine/authorization.json')))
  now=self.clock()
  if permit.get('protocol')!='ea-copy-session-v1' or permit.get('confirmed') is not True or not permit.get('issued_at',now+1)<=now<permit.get('expires_at',0):return
  rows=self.db('active-owner-snapshots');ready=[]
  def prove(row):
   try:
    owner=row.get('proof');aliases=row.get('aliases')
    if row.get('copying_enabled') is not True or not owner or not isinstance(aliases,list) or not aliases or any(not isinstance(a,str) or not re.fullmatch('[a-z][a-z0-9-]{0,47}',a) for a in aliases) or row.get('expires_at') is None or self.clock()>=float(row['expires_at']) or not self.source_ready(owner):return None
    for alias in aliases:
     cfg=DemoAccount.model_validate_json(private_file(self.root/alias/'account.json'));approval=json.loads(private_file(self.approval(self.root/alias)))
     if approval['message'].get('mentor_id')!=owner['mentor_id'] or cfg.role!='client' or not any((int(a['login']),a['server'])==(cfg.login,cfg.server) for a in owner['owned']) or not any((a.get('login'),a.get('server'),a.get('owner_id'))==(cfg.login,cfg.server,row['owner_id']) for a in permit.get('accounts',[])) or not self.active('ea-engine-worker@'+alias) or not self.capability(alias):return None
    return dict(owner_id=row['owner_id'],command_id=row['command_id'])
   except Exception:return None # No stale proof is promoted; main lifecycle handles recovery.
  from concurrent.futures import ThreadPoolExecutor
  with ThreadPoolExecutor(max_workers=max(1,(os.cpu_count() or 1)*2)) as executor:
   ready=[result for result in executor.map(prove,rows) if result is not None]
  batch=[];size=64
  for session in ready:
   item_size=len(json.dumps(session,separators=(',',':')).encode())+1
   if batch and size+item_size>7000:self.db('heartbeat-batch',sessions=batch);batch=[];size=64
   batch.append(session);size+=item_size
  if batch:self.db('heartbeat-batch',sessions=batch)
  try:
   target=self.diagnostics/'bot-readiness-last-cycle.json';fd=os.open(target,os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_NOFOLLOW,0o600)
   with os.fdopen(fd,'w') as stream:json.dump(dict(observed_at=self.clock(),checked=len(rows),ready=len(ready),financial_orders=0),stream)
  except OSError:pass
 def cycle(self):
  jobs=self.db('poll')
  # A watch/readiness failure must never precede an already queued owner Stop.
  for job in jobs:
   if job['action']=='stop':self.process(job)
  self.watch()
  starts=0
  for job in jobs:
   if job['action']!='stop':
    if starts:self.watch() # Renew existing leases between independent activations.
    self.process(job);starts+=1
 def watch(self):
  for row in self.db('watch'):
   if row['state']!='active':continue
   aliases=row['aliases']
   if os.environ.get('EA_BOT_AUTHORIZATION_MODE')=='authenticated' and os.environ.get('EA_BOT_EXECUTION_ENABLED')!='1':
    self.stop_accounts(aliases);self.quiesce_if_empty();self.finish(dict(id=row['command_id'],owner_id=row['owner_id']),'held',aliases,'EXECUTION_RECOVERY_REQUIRED');continue
   if row.get('copying_enabled') is False:
    self.stop_accounts(aliases);self.quiesce_if_empty();self.finish(dict(id=row['command_id'],owner_id=row['owner_id']),'stopped',aliases);continue
   expired=row['expires_at'] is None or self.clock()>=float(row['expires_at'])
   cutoff=float(os.environ.get('EA_BOT_AUTHORIZATION_DEADLINE','inf'))
   renewable=self.clock()<cutoff and (row['expires_at'] is None or float(row['expires_at'])<cutoff-1)
   if os.environ.get('EA_BOT_AUTHORIZATION_MODE')=='authenticated' and renewable and not emergency_stop_active() and (row['expires_at'] is None or float(row['expires_at'])-self.clock()<(600 if os.environ.get('EA_BOT_READINESS_EXTERNAL')=='1' else 120) or any(not self.active('ea-engine-worker@'+a) for a in aliases)):
    try:
     proof=self.db('validate-active',id=row['command_id'],ownerId=row['owner_id'])
     if not expired and all(self.active('ea-engine-worker@'+a) for a in aliases):
      with ExitStack() as locks:
       for alias in sorted(aliases):locks.enter_context(self.account_lifecycle(alias))
       self.renew_active(row,proof)
     else:
      renewed=self.db('renew',id=row['command_id'],ownerId=row['owner_id'],credentialHash=proof['credentialHash'])
      self.stop_accounts(aliases);self.quiesce_if_empty();self.process(renewed)
    except Exception as error:
     # A renewal RPC may fail or lose its acknowledgement without any financial
     # submission. Retain only the old lease/permit until confirmed; retry while
     # that lease is valid. Once expired, perform fresh, fenced handover above.
     transport=isinstance(error,(urllib.error.URLError,TimeoutError)) and (not isinstance(error,urllib.error.HTTPError) or 500<=error.code<600)
     if (transport or isinstance(error,Held) and str(error)=='WORKER_SESSION_UNAVAILABLE') and not expired:
      try:
       if all(self.capability(a) for a in aliases):self.db('heartbeat',id=row['command_id'],ownerId=row['owner_id'])
      except Held as held:
       self.stop_accounts(aliases);self.quiesce_if_empty();self.finish(dict(id=row['command_id'],owner_id=row['owner_id']),'held',aliases,str(held))
      except (urllib.error.URLError,TimeoutError):pass
      continue
     self.stop_accounts(aliases);self.quiesce_if_empty();self.finish(dict(id=row['command_id'],owner_id=row['owner_id']),'held',aliases,'EXECUTION_RECOVERY_REQUIRED')
    continue
   if expired or emergency_stop_active() or any(not self.active('ea-engine-worker@'+a) for a in aliases):
    self.stop_accounts(aliases);self.quiesce_if_empty();self.finish(dict(id=row['command_id'],owner_id=row['owner_id']),'expired' if expired else 'held',aliases,None if expired else 'EXECUTION_RECOVERY_REQUIRED')
   else:
    try:
     external=os.environ.get('EA_BOT_READINESS_EXTERNAL')=='1' and self.active('ea-bot-readiness-controller')
     fresh=row.get('updated_at') is not None and -5<=self.clock()-float(row['updated_at'])<4
     if external and fresh and self.active('ea-copy-engine'):continue
     proof=self.db('validate-active',id=row['command_id'],ownerId=row['owner_id'])
     if not self.source_ready(proof):continue
     for alias in aliases:
      cfg=DemoAccount.model_validate_json(private_file(self.root/alias/'account.json'))
      approval=json.loads(private_file(self.approval(self.root/alias)))
      if approval['message']['mentor_id']!=proof['mentor_id'] or not any((int(a['login']),a['server'])==(cfg.login,cfg.server) for a in proof['owned']):raise Held('OWNER_ENTITLEMENT_UNAVAILABLE')
     if not self.active('ea-copy-engine'):
      try:self.recover_consumer(row,aliases)
      except (OSError,ValueError,subprocess.SubprocessError):raise Held('EXECUTION_RECOVERY_REQUIRED') from None
     if all(self.capability(a) for a in aliases):self.db('heartbeat',id=row['command_id'],ownerId=row['owner_id'])
    except Held as exc:
     self.stop_accounts(aliases);self.quiesce_if_empty();self.finish(dict(id=row['command_id'],owner_id=row['owner_id']),'held',aliases,str(exc))
    except Exception as exc:
     # Stale heartbeat still blocks readiness; retain only safe failure frames.
     import traceback
     evidence={'observed_at':self.clock(),'error_type':type(exc).__name__,'frames':[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(exc.__traceback__)]}
     try:
      fd=os.open(self.diagnostics/'bot-controller-watch-error.json',os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
      with os.fdopen(fd,'w') as stream:json.dump(evidence,stream)
     except OSError:pass

def main():
 p=argparse.ArgumentParser();p.add_argument('--helper',type=Path,required=True);p.add_argument('--stop-only',action='store_true');p.add_argument('--scanner-only',action='store_true');p.add_argument('--serve',action='store_true');p.add_argument('--readiness-only',action='store_true');a=p.parse_args()
 if os.geteuid()!=0 or not str(a.helper).startswith('/opt/ea-cloud/releases/') or not a.helper.is_file():raise Held('PRIVATE_BOT_HOST_REQUIRED')
 lock=Path('/run/ea-bot-readiness-controller.lock' if a.readiness_only else '/run/ea-scanner-session-controller.lock' if a.scanner_only else '/run/ea-bot-stop-controller.lock' if a.stop_only else '/run/ea-bot-session-controller.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 c=Controller(a.helper)
 while True:
  if a.readiness_only:c.readiness_cycle()
  elif a.scanner_only:
   import importlib.util
   spec=importlib.util.spec_from_file_location('scanner_controller',Path(__file__).with_name('scanner-session-controller.py'));scanner=importlib.util.module_from_spec(spec);spec.loader.exec_module(scanner);scanner.cycle(c)
  elif a.stop_only:c.stop_cycle()
  else:c.cycle()
  if not a.serve:break
  time.sleep(.5)
if __name__=='__main__':
 try:main()
 except Exception as exc:
  import traceback
  print(json.dumps({'event':'bot_controller_held','error_type':type(exc).__name__,'frames':[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(exc.__traceback__)]}),file=sys.stderr,flush=True)
  raise SystemExit('BOT_SESSION_CONTROLLER_HELD: preserve stops, policies, sessions and journals') from None
