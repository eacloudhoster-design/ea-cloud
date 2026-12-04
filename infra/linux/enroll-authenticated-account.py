#!/usr/bin/env python3
"""Link a managed account only through the ORIGINAL authenticated application API.
No owner-ID argument, token generation, session forging, execution approval or orders.
"""
import argparse,json,os,re,stat,subprocess,urllib.request,urllib.error
from pathlib import Path

def protected(path):
 path=Path(path);fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb') as f:
  m=os.fstat(f.fileno())
  if not stat.S_ISREG(m.st_mode) or m.st_uid!=0 or m.st_mode&0o077 or m.st_size>32768:raise ValueError('Private root-owned input required')
  return f.read(32769)
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kw):return None

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--alias',required=True);p.add_argument('--session-cookie-file',required=True,type=Path);p.add_argument('--check-only',action='store_true');p.add_argument('--confirm-account-owner',action='store_true');a=p.parse_args()
 if os.geteuid()!=0 or not re.fullmatch('[a-z][a-z0-9-]{0,47}',a.alias):raise ValueError('Managed root account alias required')
 if not a.check_only and not a.confirm_account_owner:raise ValueError('Original account owner confirmation required')
 cookie=protected(a.session_cookie_file).decode().strip()
 if not cookie or any(ord(c)<32 or ord(c)==127 for c in cookie) or '=' not in cookie:raise ValueError('Existing authenticated cookie header required')
 root=Path('/etc/ea-cloud/engine-accounts')/a.alias;cfg=json.loads(protected(root/'account.json'))
 if cfg['role'] not in ('client','mentor'):raise ValueError('Managed role unavailable')
 route='/api/'+('app' if cfg['role']=='client' else 'admin')+'/mt5-accounts'
 headers={'Cookie':cookie,'x-ea-cloud-origin-token':protected('/etc/ea-cloud/management-api/origin-token').decode().strip(),'Origin':'https://eacloudhoster.online','Content-Type':'application/json'}
 opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect)
 def call(body=None):
  request=urllib.request.Request('http://127.0.0.1:8006'+route,headers=headers,data=json.dumps(body).encode() if body else None)
  with opener.open(request,timeout=45) as response:
   payload=response.read(1048577)
   if len(payload)>1048576:raise ValueError('Account API response exceeds technical transport budget')
   return json.loads(payload)
 call() # Must prove a real existing session BEFORE resolving broker credentials.
 if a.check_only:print(json.dumps(dict(alias=a.alias,authenticated_session=True,ownership_written=False,execution_enabled=False)));return
 password=subprocess.check_output(['systemd-creds','decrypt','--name=broker-password',str(root/'broker-password.cred'),'-'],stderr=subprocess.DEVNULL).decode().rstrip('\r\n')
 result=call(dict(login=str(cfg['login']),server=cfg['server'],broker=cfg['broker'],password=password))
 if result.get('verified') is not True or result.get('connected') is not True:raise ValueError('Fresh broker verification required')
 print(json.dumps(dict(alias=a.alias,authenticated_session=True,account_id=result.get('id'),ownership_written=True,execution_enabled=False,worker_session_started=False)))
if __name__=='__main__':
 try:main()
 except urllib.error.HTTPError as e:raise SystemExit('AUTHENTICATED_ENROLLMENT_REJECTED: HTTP '+str(e.code)) from None
 except Exception:raise SystemExit('AUTHENTICATED_ENROLLMENT_HELD: verify original session, owner confirmation and managed account') from None
