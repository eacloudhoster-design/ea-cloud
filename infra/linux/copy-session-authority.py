#!/usr/bin/env python3
"""Explicit copier permit. No stop changes, SDK sessions, service start or orders."""
import argparse,json,os,secrets,time,urllib.request,subprocess,hashlib
from pathlib import Path
import sys,importlib.util
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'vps-mt5-service'))
from demo_worker import DemoAccount
from session_authority import private_file
from real_mt5_adapter import verify_session_grant
_spec=importlib.util.spec_from_file_location('bot_controller_authority',ROOT/'infra/provisioning/bot-session-controller.py');_controller=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(_controller)


def bounded_copy_deadline(now,seconds,command_deadline,session_deadlines):
 import math
 if type(seconds) is not int or not 1<=seconds<=3600 or not session_deadlines:raise ValueError('Bounded existing sessions required')
 values=[now+seconds,*session_deadlines]
 if command_deadline is not None:values.append(command_deadline)
 if any(type(x) not in (int,float) or not math.isfinite(x) for x in [now,*values]):raise ValueError('Finite authority deadlines required')
 deadline=min(values)
 if deadline<=now:raise ValueError('Existing authority expired')
 return deadline

def eligible_sessions(sessions,owners,registry,prove):
 ready=[]
 for session in sessions:
  if not any((r['login'],r['server'],r['owner_id'],r['owner_kind'])==(session['login'],session['server'],session['owner_id'],'client') for r in owners):continue
  binding=next((r for r in registry if (r['login'],r['server'],r.get('owner_id'))==(session['login'],session['server'],session['owner_id']) and r.get('enrollment_state')=='owned_session'),None)
  if binding is None:continue
  try:
   if prove(session,binding):ready.append(session)
  except Exception:pass
 return ready

def require_receiving_identities(sessions,required):
 if any(not isinstance(value,str) or not __import__('re').fullmatch('[a-f0-9]{64}',value) for value in required):raise ValueError('INVALID_REQUIRED_RECEIVING_IDENTITY')
 actual={hashlib.sha256(json.dumps([s['login'],s['server']],separators=(',',':')).encode()).hexdigest() for s in sessions}
 if not set(required)<=actual:raise ValueError('REQUIRED_RECEIVING_ACCOUNT_UNAVAILABLE')

def publish_live_permit(permit):
 import grp
 root=Path('/run/ea-cloud-execution-gate');meta=root.lstat()
 if root.is_symlink() or meta.st_uid!=0 or meta.st_mode&0o022:raise ValueError('PRIVATE_PERMIT_MIRROR_REQUIRED')
 temporary=root/('.receiving-'+secrets.token_hex(8));fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o640)
 with os.fdopen(fd,'w') as f:
  os.fchown(f.fileno(),0,grp.getgrnam('ea-engine-api').gr_gid);os.fchmod(f.fileno(),0o640);json.dump(permit,f);f.flush();os.fsync(f.fileno())
 os.replace(temporary,root/'receiving-permit.json')

def retire_when_idle():
 import fcntl
 fd=os.open('/run/ea-copy-permit-issuer.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
 try:
  fcntl.flock(fd,fcntl.LOCK_EX)
  registry=json.loads(private_file(Path('/etc/ea-cloud/engine-router/registry.json')))
  if any(r.get('role')=='client' and r.get('standby') is False and r.get('enrollment_state')=='owned_session' for r in registry['accounts']):return False
  idle=dict(protocol='ea-copy-session-idle-v1',confirmed=True,issued_at=time.time(),accounts=[])
  permit=Path('/etc/ea-cloud/copy-engine/authorization.json')
  if permit.exists():permit.rename(permit.with_name('retired-'+str(time.time_ns())+'.json'))
  # Empty permits grant nothing. Retain an explicit idle startup credential so
  # a supervised consumer restart can keep its database connections warm.
  tmp=permit.with_name('.idle-'+secrets.token_hex(8));out=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
  with os.fdopen(out,'w') as f:json.dump(idle,f);f.flush();os.fsync(f.fileno())
  os.replace(tmp,permit);publish_live_permit(idle)
  return True
 finally:os.close(fd)

def fresh_ownership_frame(value,now=None):
 now=time.time() if now is None else now
 observed=value.get('observed_at')
 if value.get('protocol')!='ea-fresh-copy-owners-v1' or type(observed) not in (int,float) or not now-5<=observed<=now+1 or not isinstance(value.get('accounts'),list):raise ValueError('FRESH_ORIGINAL_OWNERSHIP_REQUIRED')
 seen=set()
 for row in value['accounts']:
  key=(row.get('login'),row.get('server'))
  if type(key[0]) is not int or key[0]<1 or not isinstance(key[1],str) or not key[1] or row.get('owner_kind')!='client' or row.get('role')!='client' or type(row.get('owner_id')) is not int or row['owner_id']<1 or key in seen:raise ValueError('ORIGINAL_OWNERSHIP_AMBIGUOUS')
  seen.add(key)
 return value['accounts']

def issue():
 p=argparse.ArgumentParser();p.add_argument('--seconds',type=int,default=300);p.add_argument('--expires-at',type=float);p.add_argument('--ownership-stdin',action='store_true');p.add_argument('--require-identity',action='append',default=[]);p.add_argument('--confirm-user-controlled-execution',action='store_true');a=p.parse_args()
 if os.geteuid()!=0 or not a.confirm_user_controlled_execution or not 1<=a.seconds<=3600:raise ValueError('Explicit bounded root operator authorization required')
 token=Path('/etc/ea-cloud/engine-router/router-token').read_text().strip()
 r=urllib.request.Request('http://127.0.0.1:8004/observer/receiving-sessions',headers={'Authorization':'Bearer '+token})
 with urllib.request.urlopen(r,timeout=10) as response:sessions=json.load(response)['sessions']
 if not sessions:raise ValueError('At least one explicitly owned SDK execution session required')
 registry=json.loads(Path('/etc/ea-cloud/engine-router/registry.json').read_text())['accounts']
 export=Path(__file__).resolve().parents[1]/'provisioning/export-engine-bindings.cjs'
 identities=[hashlib.sha256(json.dumps([s['login'],s['server']],separators=(',',':')).encode()).hexdigest() for s in sessions]
 if a.ownership_stdin:
  raw=sys.stdin.buffer.read(1048577)
  if len(raw)>1048576:raise ValueError('PRIVATE_OWNERSHIP_FRAME_TOO_LARGE')
  owners=fresh_ownership_frame(json.loads(raw))
 else:
  proof=subprocess.run(['node',str(export),'--owned-identities'],input=json.dumps(identities).encode(),capture_output=True,check=True,timeout=120);owners=json.loads(proof.stdout)
 def prove(session,binding):
  credential=Path('/etc/ea-cloud/engine-accounts')/binding['alias']/'broker-password.cred'
  password=subprocess.check_output(['systemd-creds','decrypt','--name=broker-password',str(credential),'-'],stderr=subprocess.DEVNULL).decode().rstrip('\r\n')
  request=urllib.request.Request('http://127.0.0.1:8004/observer/account-capabilities',data=json.dumps(dict(login=session['login'],server=session['server'],password=password)).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
  with urllib.request.urlopen(request,timeout=20) as response:cap=json.load(response)
  return cap.get('execution_enabled') is True and cap.get('simulation') is False
 requested=len(sessions);sessions=eligible_sessions(sessions,owners,registry,prove)
 if not sessions:raise ValueError('No originally owned receiving session has verified execution capability')
 require_receiving_identities(sessions,a.require_identity)
 mirror=json.loads(Path('/run/ea-cloud-execution-gate/state.json').read_text());now=time.time()
 if mirror.get('stops_active') is not False or not 0<=now-mirror['observed_at']<=3 or now>=mirror['expires_at']:raise ValueError('Emergency gate remains closed')
 root=Path('/etc/ea-cloud/copy-engine');root.mkdir(mode=0o700,exist_ok=True)
 session_deadlines=[];requested_deadline=now+a.seconds
 for session in sessions:
  binding=next(r for r in registry if (r['login'],r['server'],r.get('owner_id'))==(session['login'],session['server'],session['owner_id']))
  d=Path('/etc/ea-cloud/engine-accounts')/binding['alias'];cfg=DemoAccount.model_validate_json(private_file(d/'account.json'));gateway=private_file(d/'gateway-id').decode().strip()
  key=bytes.fromhex(subprocess.check_output(['systemd-creds','decrypt','--name=mt5-session-verifier-key',str(d/'mt5-session-verifier-key.cred'),'-'],stderr=subprocess.DEVNULL).decode().strip());grant=verify_session_grant(private_file(d/'mt5-session-authorization'),key,cfg,gateway,int(now*1000))
  approval=json.loads(private_file(d/('bot-execution-approval.json' if (d/'bot-execution-approval.json').exists() else 'bot-demo-approval.json')));_controller.approved_seconds(cfg,session['owner_id'],approval,key,gateway,now)
  if grant.scope!='connect-execute-'+cfg.account_mode:raise ValueError('Existing execution scope required')
  session_deadlines.extend([grant.expires_ms/1000,approval['message']['expires_at']])
 now=time.time();deadline=bounded_copy_deadline(now,a.seconds,min(requested_deadline,a.expires_at) if a.expires_at is not None else requested_deadline,session_deadlines)
 permit=dict(protocol='ea-copy-session-v1',confirmed=True,issued_at=now,expires_at=deadline,accounts=[{k:r[k] for k in ('login','server','owner_id')} for r in sessions])
 temporary=root/('.permit-'+secrets.token_hex(8));fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'w') as f:json.dump(permit,f);f.flush();os.fsync(f.fileno())
 os.replace(temporary,root/'authorization.json');publish_live_permit(permit);print(json.dumps(dict(permit_issued=True,seconds=a.seconds,service_started=False,orders_submitted=0,eligible_accounts=len(sessions),unavailable_accounts=requested-len(sessions))))
def main():
 import fcntl
 fd=os.open('/run/ea-copy-permit-issuer.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
 try:
  fcntl.flock(fd,fcntl.LOCK_EX);issue()
 except Exception as error:
  value=dict(observed_at=time.time(),error_type=type(error).__name__,reason=str(error) if type(error) is ValueError else None,http_status=getattr(error,'code',None))
  target=Path('/var/lib/ea-cloud/validation/copy-permit-last-error.json');out=os.open(target,os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_NOFOLLOW,0o600)
  with os.fdopen(out,'w') as stream:json.dump(value,stream)
  raise
 finally:os.close(fd)
if __name__=='__main__':main()
