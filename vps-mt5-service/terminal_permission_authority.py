"""Root-only follower permission setup after original-owner proof and SDK grant issuance."""
import hashlib,hmac,json,os,pwd,subprocess,time
from pathlib import Path
from demo_worker import DemoAccount,emergency_stop_active
from real_mt5_adapter import verify_session_grant,assignment_digest
from session_authority import private_file

def permission_packet(config,owner,frame,key,gateway,approval,now=None):
 now=time.time() if now is None else now
 grant=verify_session_grant(frame,key,config,gateway,int(now*1000))
 if grant.scope!='connect-execute-'+config.account_mode or grant.expires_ms<=int((now+45)*1000):raise ValueError('Fresh execution grant required')
 if owner.get('owner_kind')!='client' or owner.get('role')!='client' or type(owner.get('owner_id')) is not int or owner['owner_id']<1:raise ValueError('Original follower owner required')
 if any(owner.get(a)!=getattr(config,b) for a,b in [('login','login'),('server','server'),('broker','broker'),('mode','account_mode')]):raise ValueError('Follower identity mismatch')
 if config.risk_policy is None or config.risk_policy.tenant_id!='client:'+str(owner['owner_id']):raise ValueError('Owned risk policy required')
 message=approval['message'];digest=hmac.new(key,b'ea-bot-execution-approval\0'+json.dumps(message,sort_keys=True,separators=(',',':'),allow_nan=False).encode(),hashlib.sha256).hexdigest()
 if not hmac.compare_digest(approval['mac'],digest) or message.get('protocol')!='ea-bot-execution-approval-v1' or message.get('confirmed') is not True or message.get('owner_id')!=owner['owner_id'] or message.get('assignment_digest')!=assignment_digest(config.model_copy(update={'enabled':False,'execution_approved':False}),gateway) or not message['issued_at']<=now<message['expires_at']-45:raise ValueError('Current bounded owner approval required')
 if message.get('account_mode')!=config.account_mode or config.account_mode=='live' and message.get('live_execution_confirmed') is not True:raise ValueError('Mode-bound execution approval required')
 return dict(protocol='ea-follower-permissions-v1',terminal_path=config.terminal_path,login=config.login)

def configure(directory,home):
 if os.geteuid()!=0:raise ValueError('Root permission authority required')
 if emergency_stop_active():raise ValueError('Emergency stop active')
 cfg=DemoAccount.model_validate_json(private_file(directory/'account.json'));owner=json.loads(private_file(directory/'owner-binding.json'));gateway=private_file(directory/'gateway-id').decode().strip()
 key=bytes.fromhex(subprocess.check_output(['systemd-creds','decrypt','--name=mt5-session-verifier-key',str(directory/'mt5-session-verifier-key.cred'),'-'],stderr=subprocess.DEVNULL).decode().strip())
 packet=permission_packet(cfg,owner,private_file(directory/'mt5-session-authorization'),key,gateway,json.loads(private_file(directory/'bot-execution-approval.json')))
 return run_bound_ui(directory,home,cfg,packet)

def run_bound_ui(directory,home,cfg,packet,entry_name='follower_permissions_ui.py',success_field='permissions_applied'):
 account=pwd.getpwuid(home.stat().st_uid)
 if home!=home.resolve() or account.pw_name!='ea-account-'+directory.name or cfg.terminal_path!='Z:'+str(home/'terminal/terminal64.exe').replace('/','\\'):raise ValueError('Bound follower prefix required')
 env={**os.environ,'HOME':str(home),'WINEPREFIX':str(home/'wine'),'WINEDEBUG':'-all'}
 for line in (directory/'runtime.env').read_text().splitlines():
  if '=' in line:
   k,v=line.split('=',1)
   if k in ('DISPLAY','XAUTHORITY'):env[k]=v.strip('"\'')
 if 'DISPLAY' not in env:
  for line in ((Path('/var/lib/ea-cloud/private-provisioner')/(directory.name+'-runtime.env')) if home.parent==Path('/var/lib/ea-cloud/selfservice-accounts') else Path('/etc/ea-cloud/accounts')/directory.name/'runtime.env').read_text().splitlines():
   if '=' in line:
    k,v=line.split('=',1)
    if k in ('DISPLAY','XAUTHORITY'):env[k]=v.strip('"\'')
 entry='Z:'+str(Path(__file__).with_name(entry_name)).replace('/','\\')
 # Wine services may inherit output handles after the requested process exits.
 # Private files avoid waiting forever for descendant pipe EOF.
 import tempfile
 with tempfile.TemporaryFile(mode='w+t') as output, tempfile.TemporaryFile(mode='w+t') as errors:
  r=subprocess.run(['runuser','-u',account.pw_name,'--','/opt/wine-stable/bin/wine',str(home/'python/python.exe'),entry],input=json.dumps(packet),text=True,stdout=output,stderr=errors,timeout=65,env=env)
  output.seek(0);reply=output.read(8192)
 try:result=json.loads(reply.strip().splitlines()[-1])
 except Exception:raise ValueError('Follower terminal permission UI unavailable') from None
 if r.returncode or not result.get(success_field):
  path=Path('/var/lib/ea-cloud/validation/follower-permission-last-result.json');fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
  with os.fdopen(fd,'w') as stream:json.dump(result,stream)
  raise ValueError('Follower terminal permission configuration held')
 return result


def revoke(directory,home):
 if os.geteuid()!=0:raise ValueError('ROOT_STOP_PERMISSION_AUTHORITY_REQUIRED')
 cfg=DemoAccount.model_validate_json(private_file(directory/'account.json'));owner=json.loads(private_file(directory/'owner-binding.json'))
 if cfg.role!='client' or cfg.enabled or cfg.execution_approved or owner.get('owner_kind')!='client' or owner.get('role')!='client' or (owner.get('login'),owner.get('server'),owner.get('broker'))!=(cfg.login,cfg.server,cfg.broker):raise ValueError('STOPPED_ORIGINAL_CLIENT_REQUIRED')
 if subprocess.run(['systemctl','is-active','--quiet','ea-engine-worker@'+directory.name+'.service'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=3).returncode==0:raise ValueError('STOP_SDK_BEFORE_PERMISSION_REVOCATION')
 packet=dict(protocol='ea-follower-permissions-revoke-v1',terminal_path=cfg.terminal_path,login=cfg.login)
 return run_bound_ui(directory,home,cfg,packet,success_field='permissions_revoked')


def configure_in_service(directory,home,*,revoke_only=False):
 # The command consumer has PrivateTmp; Wine must use its existing account server.
 # Keep that consumer sandbox intact and isolate this bounded, grant-checked UI step.
 import secrets,sys
 unit='ea-follower-permissions-'+directory.name+'-'+secrets.token_hex(4)
 command=['systemd-run','--quiet','--wait','--pipe','--collect','--unit='+unit,'-p','NoNewPrivileges=yes','-p','ProtectSystem=strict','-p','ProtectHome=yes','-p','ReadWritePaths='+str(home)+' /tmp /var/lib/ea-cloud/validation','-p','PrivateTmp=no',sys.executable,str(Path(__file__).resolve()),'--directory',str(directory),'--home',str(home)]
 if revoke_only:command.append('--revoke')
 result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=80)
 if result.returncode:
  # Persist bounded helper diagnostics privately; never include credentials.
  path=Path('/var/lib/ea-cloud/validation/follower-permission-service-error.json')
  fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
  with os.fdopen(fd,'w') as stream:json.dump({'returncode':result.returncode,'stdout':result.stdout[-3000:],'stderr':result.stderr[-1000:]},stream)
  raise ValueError('Follower terminal permission service failed; see protected diagnostic')

if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--directory',type=Path,required=True);p.add_argument('--home',type=Path,required=True);p.add_argument('--revoke',action='store_true');a=p.parse_args()
 try:print(json.dumps(revoke(a.directory,a.home) if a.revoke else configure(a.directory,a.home)))
 except Exception as error:print(json.dumps({'permissions_applied':False,'error':str(error) if type(error) is ValueError else (type(error).__name__+':'+str(getattr(error,'errno','')))}));raise SystemExit(1)
