#!/usr/bin/env python3
"""Consume original authenticated demo intents. Never clears stops or sends orders."""
import argparse,hashlib,hmac,json,os,subprocess,sys,time,fcntl,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'vps-mt5-service'))
from session_authority import private_file
from demo_worker import DemoAccount,emergency_stop_active
from real_mt5_adapter import assignment_digest,verify_session_grant

class Held(Exception):pass

def approved_seconds(config,owner,frame,key,gateway,now=None):
 now=time.time() if now is None else now;m=frame['message']
 canonical=json.dumps(m,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
 digest=hmac.new(key,b'ea-bot-demo-approval\0'+canonical,hashlib.sha256).hexdigest()
 disabled=config.model_copy(update={'enabled':False,'execution_approved':False})
 if not hmac.compare_digest(frame['mac'],digest) or m.get('protocol')!='ea-bot-demo-approval-v1' or m.get('confirmed') is not True or m.get('owner_id')!=owner or config.account_mode!='demo' or config.role!='client' or config.risk_policy is None or config.risk_policy.tenant_id!='client:'+str(owner) or m.get('assignment_digest')!=assignment_digest(disabled,gateway):raise Held('DEMO_APPROVAL_REQUIRED')
 duration=m.get('max_session_seconds');expires=m.get('expires_at');issued=m.get('issued_at')
 if type(duration) is not int or not 1<=duration<=3600 or type(expires) not in (int,float) or type(issued) not in (int,float) or not issued<=now<expires or expires-issued>3600:raise Held('DEMO_APPROVAL_REQUIRED')
 return min(duration,int(expires-now))

class Controller:
 def __init__(self,helper,*,run=subprocess.run,clock=time.time,account_root=Path('/etc/ea-cloud/engine-accounts')):self.helper,self.run,self.clock,self.root=helper,run,clock,account_root
 def db(self,action,**fields):
  r=self.run(['node',str(self.helper)],input=json.dumps(dict(action=action,**fields)).encode(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=25,check=False);d=json.loads(r.stdout)
  if isinstance(d,dict) and d.get('error'):raise Held(d['error'] if d['error'] in ('OWNER_SESSION_UNAVAILABLE','OWNER_ENTITLEMENT_UNAVAILABLE','MENTOR_ALLOCATION_REQUIRED','ACCOUNT_NOT_CONNECTED') else 'EXECUTION_RECOVERY_REQUIRED')
  if r.returncode:raise Held('EXECUTION_RECOVERY_REQUIRED')
  return d
 def latest(self,job):return self.db('latest',id=job['id'],ownerId=job['owner_id'])['latest']
 def command(self,args,timeout=120):return self.run(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=timeout)
 def active(self,unit):return self.run(['systemctl','is-active','--quiet',unit],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5).returncode==0
 def aliases(self,owner):
  import sqlite3
  with sqlite3.connect('file:/var/lib/ea-cloud/engine-enrollment/enrollments.sqlite3?mode=ro',uri=True) as c:return [a for (a,) in c.execute("SELECT alias FROM accounts WHERE owner_kind='client' AND owner_id=?",[owner])]
 def stop_accounts(self,aliases):
  for alias in aliases:self.command([sys.executable,str(ROOT/'infra/provisioning/engine-controller.py'),'stop','--alias',alias])
 def quiesce_if_empty(self):
  if not self.active('ea-copy-engine'):return
  registry=json.loads(private_file(Path('/etc/ea-cloud/engine-router/registry.json')))
  if any(r.get('role')=='client' and r.get('standby') is False and r.get('enrollment_state')=='owned_session' for r in registry['accounts']):return
  self.command(['systemctl','stop','ea-copy-engine'],timeout=80)
  permit=Path('/etc/ea-cloud/copy-engine/authorization.json')
  if permit.exists():permit.rename(permit.with_name('retired-'+str(time.time_ns())+'.json'))
 def finish(self,job,state,aliases,code=None,expires=None):
  result=self.db('finish',id=job['id'],ownerId=job['owner_id'],state=state,aliases=aliases,errorCode=code,expiresAt=expires)
  print(json.dumps(dict(event='bot_execution_transition',command_id=job['id'],state=state if result['applied'] else 'superseded',error_code=code,accounts=len(aliases))),flush=True)
  return result
 def process(self,job):
  aliases=self.aliases(job['owner_id']);started=[];previous_expiry=None
  if job['state']=='claimed':
   self.stop_accounts(aliases);self.finish(job,'held',aliases,'EXECUTION_RECOVERY_REQUIRED');return
  if not self.db('claim',id=job['id'],ownerId=job['owner_id'])['claimed']:return
  if job['action']=='stop':self.stop_accounts(aliases);self.quiesce_if_empty();self.finish(job,'stopped',aliases);return
  try:
   if os.environ.get('EA_BOT_EXECUTION_ENABLED')!='1':raise Held('DEMO_APPROVAL_REQUIRED')
   owner=self.db('authorize',id=job['id'],ownerId=job['owner_id']);approved=[]
   for alias in aliases:
    d=self.root/alias;cfg=DemoAccount.model_validate_json(private_file(d/'account.json'))
    if not any((int(r['login']),r['server'])==(cfg.login,cfg.server) for r in owner['owned']):continue
    if not (d/'bot-demo-approval.json').exists():continue
    encrypted=private_file(d/'mt5-session-verifier-key.cred')
    key=bytes.fromhex(self.run(['systemd-creds','decrypt','--name=mt5-session-verifier-key','-','-'],input=encrypted,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=5).stdout.decode().strip())
    seconds=approved_seconds(cfg,job['owner_id'],json.loads(private_file(d/'bot-demo-approval.json')),key,private_file(d/'gateway-id').decode().strip(),self.clock())
    frame=json.loads(private_file(d/'bot-demo-approval.json'))
    if frame['message'].get('mentor_id')!=owner['mentor_id']:raise Held('DEMO_APPROVAL_REQUIRED')
    active=self.active('ea-engine-worker@'+alias)
    if active:
     frame=private_file(d/'mt5-session-authorization');verify_session_grant(frame,key,cfg,private_file(d/'gateway-id').decode().strip(),int(self.clock()*1000))
     message=json.loads(frame)['message']
     if message['scope']!='connect-execute-demo':raise Held('DEMO_APPROVAL_REQUIRED')
     seconds=min(seconds,int(message['expires_ms']/1000-self.clock()))
    if seconds>0:approved.append((alias,cfg,seconds,active))
   if not approved:raise Held('DEMO_APPROVAL_REQUIRED')
   if emergency_stop_active():raise Held('EMERGENCY_STOP_ACTIVE')
   # Never restart a consumer until its in-flight database work has drained.
   if self.active('ea-copy-engine'):
    previous_expiry=json.loads(private_file(Path('/etc/ea-cloud/copy-engine/authorization.json')))['expires_at']
    self.command(['systemctl','stop','ea-copy-engine'],timeout=80)
    result=self.command(['systemctl','show','ea-copy-engine','-p','Result','--value']).stdout.decode().strip()
    if result!='success':raise Held('EXECUTION_RECOVERY_REQUIRED')
   expiry=self.clock()+min(a[2] for a in approved)
   for alias,cfg,seconds,active in approved:
    if not self.latest(job):raise Held('SESSION_SUPERSEDED')
    fresh=self.db('authorize',id=job['id'],ownerId=job['owner_id'])
    if fresh['mentor_id']!=owner['mentor_id']:raise Held('DEMO_APPROVAL_REQUIRED')
    if active:continue
    started.append(alias)
    self.command([sys.executable,str(ROOT/'infra/provisioning/engine-controller.py'),'start','--alias',alias,'--scope','connect-execute-demo','--seconds',str(seconds),'--confirm-user-controlled-execution'])
    # Official worker SDK/capability proof; the issuer performs no order request.
   if not self.latest(job):raise Held('SESSION_SUPERSEDED')
   self.db('authorize',id=job['id'],ownerId=job['owner_id'])
   end=self.clock()+45
   while True:
    if not self.latest(job):raise Held('SESSION_SUPERSEDED')
    try:
     self.command([sys.executable,str(ROOT/'infra/linux/copy-session-authority.py'),'--seconds',str(max(1,int(expiry-self.clock()))),'--confirm-user-controlled-execution'],timeout=30);break
    except subprocess.SubprocessError:
     if self.clock()>=end or self.clock()>=expiry:raise Held('WORKER_SESSION_UNAVAILABLE')
     time.sleep(1)
   self.command(['systemctl','start','ea-copy-engine'])
   if not self.active('ea-copy-engine'):raise Held('WORKER_SESSION_UNAVAILABLE')
   if not self.finish(job,'active',[a[0] for a in approved],expires=expiry)['applied']:
    self.stop_accounts(started)
  except Exception as exc:
   self.stop_accounts(aliases)
   if previous_expiry and previous_expiry>self.clock()+1:
    try:
     self.command([sys.executable,str(ROOT/'infra/linux/copy-session-authority.py'),'--seconds',str(int(previous_expiry-self.clock())),'--confirm-user-controlled-execution'],timeout=120)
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
  with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=15) as r:d=json.load(r)
  return d.get('execution_enabled') is True and d.get('simulation') is False and d.get('account_mode')=='demo' and d.get('emergency_stop_active') is False and d.get('journal_holds')==0
 def watch(self):
  for row in self.db('watch'):
   if row['state']!='active':continue
   aliases=row['aliases']
   if row.get('copying_enabled') is False:
    self.stop_accounts(aliases);self.quiesce_if_empty();self.finish(dict(id=row['command_id'],owner_id=row['owner_id']),'stopped',aliases);continue
   expired=row['expires_at'] is None or self.clock()>=float(row['expires_at'])
   if expired or emergency_stop_active() or not self.active('ea-copy-engine') or any(not self.active('ea-engine-worker@'+a) for a in aliases):
    self.stop_accounts(aliases);self.quiesce_if_empty();self.finish(dict(id=row['command_id'],owner_id=row['owner_id']),'expired' if expired else 'held',aliases,None if expired else 'EXECUTION_RECOVERY_REQUIRED')
   else:
    try:
     if all(self.capability(a) for a in aliases):self.db('heartbeat',id=row['command_id'],ownerId=row['owner_id'])
    except Exception:pass # Stale heartbeat blocks readiness; per-order gates/reconnection remain authoritative.

def main():
 p=argparse.ArgumentParser();p.add_argument('--helper',type=Path,required=True);a=p.parse_args()
 if os.geteuid()!=0 or not str(a.helper).startswith('/opt/ea-cloud/releases/') or not a.helper.is_file():raise Held('PRIVATE_BOT_HOST_REQUIRED')
 lock=Path('/run/ea-bot-session-controller.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 c=Controller(a.helper);c.watch()
 for job in c.db('poll'):c.process(job)
if __name__=='__main__':
 try:main()
 except Exception:raise SystemExit('BOT_SESSION_CONTROLLER_HELD: preserve stops, policies, sessions and journals') from None
