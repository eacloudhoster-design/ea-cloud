#!/usr/bin/env python3
"""Private owner login through normal EA Cloud HTTPS endpoints. Never authorizes trading."""
import argparse,getpass,hmac,http.cookiejar,json,os,re,secrets,stat,sys,time,urllib.request,urllib.error
from pathlib import Path
ORIGIN='https://eacloudhoster.online'
HOST='eacloudhoster.online'
PLAN=Path('/root/ea-cloud-paired-demo-approval.pending.json')
SESSIONS=Path('/root/ea-demo-sessions')
ROUTES={
 'mentor':('/api/auth/login','/api/auth/me','/api/auth/logout','ea_portal_session'),
 'client':('/api/app/login','/api/app/me','/api/app/logout','ea_client_session')}
ALLOWED={('POST',r[i]) for r in ROUTES.values() for i in [0,2]}|{('GET',r[1])for r in ROUTES.values()}|{('GET','/api/admin/mt5/status'),('GET','/api/app/engine/status')}
MESSAGES={
 'SIGNIN_REJECTED':'Sign-in rejected. Check the original owner credentials and account approval.',
 'SERVICE_UNAVAILABLE':'Authentication service unavailable. No security settings were changed; retry normal sign-in later.',
 'EDGE_BLOCKED':'The HTTPS security layer rejected this login client. Protections were preserved; report this status without sending credentials.',
 'RATE_LIMITED':'Sign-in rate limit reached. Wait for the normal application limit to reset; do not retry repeatedly.',
 'REDIRECT_REFUSED':'Unexpected redirect refused; credentials were not forwarded.',
 'WRONG_OWNER':'This session does not belong to the original selected account owner.',
 'LICENCE_MISMATCH':'The client licence does not authorize the selected master owner.',
 'SESSION_REQUIRED':'A genuine authenticated session is required. Run interactive login for this owner.',
 'CONNECTION_UNVERIFIED':'Owner authentication succeeded, but the selected demo account connection needs verification.',
 'PRIVATE_FILE_REQUIRED':'A private root-owned regular file and protected directory are required.',
 'TTY_REQUIRED':'Run this command in your trusted interactive SSH terminal; do not enter credentials in chat.',
 'UNSUPPORTED_PAIR':'The protected input must select the existing demo master794 and follower588.',
 'SESSION_COOKIE_REQUIRED':'The server did not issue the required secure owner session; no session was fabricated.'}
class Held(Exception):
 def __init__(self,code,**diagnostic):
  super().__init__(code);self.diagnostic={k:v for k,v in diagnostic.items() if k in ('method','path','http_status','phase','api_code')}

ERROR_CODES={
 'Invalid credentials':'INVALID_CREDENTIALS','Unauthorized':'SESSION_REJECTED',
 'Email and password required':'MISSING_CREDENTIALS','pending_approval':'ACCOUNT_NOT_APPROVED',
 'MENTOR_VERIFICATION_UNAVAILABLE':'MASTER_STATUS_UNAVAILABLE',
 'ORIGIN_AUTH_REQUIRED':'ORIGIN_AUTH_REQUIRED','ORIGIN_AUTH_UNAVAILABLE':'ORIGIN_AUTH_UNAVAILABLE',
 'SESSION_LICENCE_EXPIRED':'SESSION_LICENCE_EXPIRED','SESSION_LICENCE_REVOKED':'SESSION_LICENCE_REVOKED',
 'SESSION_LICENCE_INACTIVE':'SESSION_LICENCE_INACTIVE','SESSION_LICENCE_ASSOCIATION_MISMATCH':'LICENCE_MISMATCH',
 'SESSION_LICENCE_NOT_FOUND':'SESSION_LICENCE_NOT_FOUND','SESSION_ACCOUNT_NOT_APPROVED':'ACCOUNT_NOT_APPROVED'}
MESSAGES.update({
 'MASTER_STATUS_UNAVAILABLE':'Mentor authentication is valid, but the master broker verification service is unavailable. Preserve the owner sessions; do not re-enter credentials for this service error.',
 'INVALID_CREDENTIALS':'The production login endpoint rejected the submitted credentials before session, approval or ownership checks. The password was not changed or trimmed.',
 'SESSION_REJECTED':'The profile endpoint rejected the session cookie. This is a session-validation failure, not a password rejection.',
 'MISSING_CREDENTIALS':'The login endpoint received an empty email or password.',
 'ACCOUNT_NOT_APPROVED':'Credentials were accepted for an account that is not approved for execution.',
 'CLIENT_SETUP_REQUIRED':'Credentials were accepted, but the client application returned setup-only access; an eligible existing licence is required.',
 'ORIGIN_AUTH_REQUIRED':'The application origin gate rejected the request before credential verification. Security protections remain enabled.',
 'ORIGIN_AUTH_UNAVAILABLE':'The application origin authentication configuration is unavailable.',
 'SESSION_LICENCE_EXPIRED':'The profile session was recognized, but its existing licence has expired.',
 'SESSION_LICENCE_REVOKED':'The profile session was recognized, but its existing licence is revoked.',
 'SESSION_LICENCE_INACTIVE':'The profile session was recognized, but its existing licence is inactive.',
 'SESSION_LICENCE_NOT_FOUND':'The profile session was recognized, but its linked licence was not found.',
 'INPUT_CONTROL_CHARACTERS':'Terminal control characters or paste framing were detected. No credentials were sent. Retry with a plain-text paste in your trusted terminal.',
 'PASSWORD_CONFIRMATION_MISMATCH':'The two hidden password entries differ. Nothing was sent; retry the client password carefully.',
 'API_REQUEST_REJECTED':'The API rejected the request with an unrecognized error. Only safe status/endpoint metadata was recorded.'})

def api_error(method,path,status,headers,raw):
 code='SERVICE_UNAVAILABLE';api_code=None
 try:data=json.loads(raw) if len(raw)<=16384 else {}
 except (ValueError,UnicodeError):data={}
 if isinstance(data,dict):
  for value in (data.get('code'),data.get('error')):
   if isinstance(value,str) and value in ERROR_CODES:api_code=value;code=ERROR_CODES[value];break
 if status==429:code='RATE_LIMITED'
 elif status==403 and 'text/html' in str(headers.get('Content-Type','')):code='EDGE_BLOCKED'
 elif 300<=status<400:code='REDIRECT_REFUSED'
 elif api_code is None and status<500:code='API_REQUEST_REJECTED'
 phase='broker_verification' if path in ('/api/admin/mt5/status','/api/app/engine/status') else 'credential_verification' if path.endswith('/login') else 'session_validation'
 return Held(code,method=method,path=path,http_status=status,phase=phase,api_code=code)

def normalize_email(value):return value.strip().lower()
def check_input(email,password):
 if any(ord(c)<32 or ord(c)==127 for c in email+password):raise Held('INPUT_CONTROL_CHARACTERS',phase='terminal_input')
 if not email or not password:raise Held('MISSING_CREDENTIALS',phase='terminal_input')

def hidden(prompt):
 # Disable terminal bracketed-paste framing without altering credential text.
 if sys.stderr.isatty():sys.stderr.write('\x1b[?2004l');sys.stderr.flush()
 with __import__('warnings').catch_warnings():
  __import__('warnings').simplefilter('error',getpass.GetPassWarning)
  return getpass.getpass(prompt)

class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None

def protected(path,limit=32768):
 path=Path(path)
 for parent in [path.parent,*path.parent.parents]:
  m=parent.lstat()
  if not stat.S_ISDIR(m.st_mode) or stat.S_ISLNK(m.st_mode) or m.st_uid!=0 or m.st_mode&0o022:raise Held('PRIVATE_FILE_REQUIRED')
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb') as f:
  m=os.fstat(f.fileno())
  if not stat.S_ISREG(m.st_mode) or m.st_uid!=0 or m.st_mode&0o077 or m.st_size>limit:raise Held('PRIVATE_FILE_REQUIRED')
  return f.read()

def save_cookie(path,name,value):
 if not re.fullmatch(r'ea_(portal|client)_session',name) or not re.fullmatch('[a-f0-9]{64}',value):raise Held('SESSION_COOKIE_REQUIRED')
 path=Path(path);path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 for parent in [path.parent,*path.parent.parents]:
  m=parent.lstat()
  if not stat.S_ISDIR(m.st_mode) or stat.S_ISLNK(m.st_mode) or m.st_uid!=0 or m.st_mode&0o022:raise Held('PRIVATE_FILE_REQUIRED')
 if path.exists() or path.is_symlink():protected(path)
 tmp=path.parent/('.owner-session-'+secrets.token_hex(12));fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,'w') as f:f.write(name+'='+value+'\n');f.flush();os.fsync(f.fileno())
  os.replace(tmp,path);directory=os.open(path.parent,os.O_RDONLY);os.fsync(directory);os.close(directory)
 finally:
  if tmp.exists():tmp.unlink()

class HTTPS:
 def __init__(self):
  self.jar=http.cookiejar.CookieJar();self.opener=urllib.request.build_opener(NoRedirect(),urllib.request.HTTPCookieProcessor(self.jar))
 def request(self,method,path,body=None):
  if (method,path) not in ALLOWED:raise Held('REDIRECT_REFUSED')
  headers={'Accept':'application/json','User-Agent':'EACloud-Person2-NonFinancial-Verification/1.0','Origin':ORIGIN,'Referer':ORIGIN+'/','Cache-Control':'no-store'}
  if body is not None:headers['Content-Type']='application/json'
  request=urllib.request.Request(ORIGIN+path,data=None if body is None else json.dumps(body).encode(),headers=headers,method=method)
  try:
   with self.opener.open(request,timeout=35) as r:
    raw=r.read(1048577)
    if len(raw)>1048576:raise Held('SERVICE_UNAVAILABLE')
    return json.loads(raw)
  except urllib.error.HTTPError as e:
   self.last_status=e.code
   # Parse a closed list of known errors. Never echo arbitrary response bodies.
   raise api_error(method,path,e.code,e.headers,e.read(16385)) from None
  except (urllib.error.URLError,TimeoutError,ValueError):raise Held('SERVICE_UNAVAILABLE') from None
 def token(self,name):
  cookies=[c for c in self.jar if c.name==name and c.domain.lstrip('.')==HOST and c.secure and c.path=='/api' and not c.is_expired() and c.has_nonstandard_attr('HttpOnly') and re.fullmatch('[a-f0-9]{64}',c.value or '')]
  if len(cookies)!=1:raise Held('SESSION_COOKIE_REQUIRED')
  return cookies[0].value
 def seed(self,name,token):
  if not re.fullmatch('[a-f0-9]{64}',token):raise Held('SESSION_REQUIRED')
  self.jar.set_cookie(http.cookiejar.Cookie(0,name,token,None,False,HOST,False,False,'/api',True,True,None,True,None,None,{'HttpOnly':None},False))

def validate_identity(role,data,pair):
 expected=pair[role]['owner_id']
 if not isinstance(data,dict) or type(data.get('id')) is not int or data['id']!=expected:raise Held('WRONG_OWNER',phase='owner_validation')
 if data.get('status')!='approved':raise Held('ACCOUNT_NOT_APPROVED',phase='account_approval')
 if role=='mentor' and data.get('role') not in ('mentor','superadmin'):raise Held('WRONG_OWNER')
 if role=='client' and data.get('mentorId')!=pair['mentor']['owner_id']:raise Held('LICENCE_MISMATCH')
 return data

def existing(role,pair,transport=None):
 transport=transport or HTTPS();path=Path(pair[role]['cookie_file'])
 try:
  text=protected(path).decode().strip();name=ROUTES[role][3];match=re.fullmatch(re.escape(name)+'=([a-f0-9]{64})',text)
  if not match:raise Held('SESSION_REQUIRED')
  transport.seed(name,match[1]);validate_identity(role,transport.request('GET',ROUTES[role][1]),pair)
  return transport
 except FileNotFoundError:raise Held('SESSION_REQUIRED') from None

def login(role,pair,email,password,transport=None,writer=save_cookie):
 email=normalize_email(email);check_input(email,password)
 transport=transport or HTTPS();created=False
 try:
  response=transport.request('POST',ROUTES[role][0],{'email':email,'password':password});created=True
  token=transport.token(ROUTES[role][3]);validate_identity(role,transport.request('GET',ROUTES[role][1]),pair)
  if role=='client' and isinstance(response,dict) and response.get('sessionAccess')=='setup':raise Held('CLIENT_SETUP_REQUIRED',phase='licence_validation')
  writer(Path(pair[role]['cookie_file']),ROUTES[role][3],token)
  return transport
 except Exception:
  if created:
   try:transport.request('POST',ROUTES[role][2],{})
   except Exception:pass
  raise

def pair_connections(pair,mentor,client):
 source=mentor.request('GET','/api/admin/mt5/status');follower=client.request('GET','/api/app/engine/status')
 if source.get('verified') is not True or source.get('login')!=pair['mentor']['login'] or source.get('server')!=pair['mentor']['server'] or source.get('accountMode')!='demo':raise Held('CONNECTION_UNVERIFIED',method='GET',path='/api/admin/mt5/status',http_status=200,phase='broker_verification',api_code='MASTER_STATUS_UNVERIFIED')
 a=follower.get('account') or {};c=follower.get('connection') or {}
 if c.get('verified') is not True or str(a.get('login'))!=str(pair['client']['login']) or a.get('server')!=pair['client']['server'] or c.get('mode')!='demo':raise Held('CONNECTION_UNVERIFIED',method='GET',path='/api/app/engine/status',http_status=200,phase='broker_verification',api_code=c.get('code') if c.get('code') in ('MT5_SESSION_UNAVAILABLE','MT5_BINDING_UNVERIFIED','ACCOUNT_NOT_CONFIGURED','ACCOUNT_DISCONNECTED') else 'CLIENT_STATUS_UNVERIFIED')

def load_pair():
 plan=json.loads(protected(PLAN));pair={}
 for role,alias,key,ending,kind in [('mentor',plan['source_alias'],'mentor_cookie_file','794','mentor'),('client',plan['alias'],'client_cookie_file','588','client')]:
  if not re.fullmatch('[a-z][a-z0-9-]{0,47}',alias):raise Held('UNSUPPORTED_PAIR')
  root=Path('/etc/ea-cloud/engine-accounts')/alias;binding=json.loads(protected(root/'owner-binding.json'));cfg=json.loads(protected(root/'account.json'))
  if cfg.get('account_mode')!='demo' or cfg.get('role')!=kind or binding.get('role')!=kind or binding.get('mode')!='demo' or not str(cfg.get('login')).endswith(ending) or binding.get('owner_kind')!=kind or type(binding.get('owner_id')) is not int or binding['owner_id']<=0 or (binding.get('login'),binding.get('server'))!=(cfg['login'],cfg['server']):raise Held('UNSUPPORTED_PAIR')
  path=Path(plan[key])
  if path.parent!=SESSIONS or path.name!=('mentor-794.portal.cookie' if role=='mentor' else 'jm-client-demo.client.cookie'):raise Held('PRIVATE_FILE_REQUIRED')
  pair[role]={'owner_id':binding['owner_id'],'login':cfg['login'],'server':cfg['server'],'cookie_file':str(path)}
 identity=plan.get('client_login_identity')
 if isinstance(identity,dict) and identity.get('owner_id')==pair['client']['owner_id'] and identity.get('mentor_id')==pair['mentor']['owner_id'] and isinstance(identity.get('email'),str):pair['client']['email']=normalize_email(identity['email'])
 return pair

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--role',choices=['mentor','client','both'],default='both');g=p.add_mutually_exclusive_group();g.add_argument('--verify',action='store_true');g.add_argument('--logout',action='store_true');a=p.parse_args()
 if os.geteuid()!=0:raise Held('PRIVATE_FILE_REQUIRED')
 pair=load_pair();roles=['mentor','client'] if a.role=='both' else [a.role];authenticated={}
 for role in roles:
  if a.logout:
   session=existing(role,pair);session.request('POST',ROUTES[role][2],{});Path(pair[role]['cookie_file']).unlink();print(role.capitalize()+' helper session revoked; other browser sessions preserved.');continue
  try:session=existing(role,pair)
  except Held as e:
   if a.verify or str(e) not in ('SESSION_REQUIRED','SIGNIN_REJECTED','SESSION_REJECTED','WRONG_OWNER','LICENCE_MISMATCH'):raise
   if not sys.stdin.isatty() or not sys.stderr.isatty():raise Held('TTY_REQUIRED')
   print('\n'+role.capitalize()+' owner: normal application sign-in. Password entries are hidden and never logged.')
   if role=='client' and pair[role].get('email'):
    email=pair[role]['email'];print('Using the existing approved client email bound to follower ending588; no email re-entry is needed.')
   else:email=normalize_email(hidden('EA Cloud owner email (hidden): '))
   password=hidden('EA Cloud '+role+' password (hidden): ')
   if role=='client':
    confirmation=hidden('Repeat the same client password (hidden): ')
    if not hmac.compare_digest(password.encode('utf8'),confirmation.encode('utf8')):raise Held('PASSWORD_CONFIRMATION_MISMATCH',phase='terminal_input')
    confirmation=''
   session=login(role,pair,email,password);password='';email=''
  authenticated[role]=session;print(role.capitalize()+' identity verified; protected session available. No execution permission granted.')
 if a.role=='both' and not a.logout:
  pair_connections(pair,authenticated['mentor'],authenticated['client'])
  print('Original owners, current licence relationship and demo794 -> 588 connections verified. Execution remains disabled pending explicit authorization.')
if __name__=='__main__':
 try:main()
 except (KeyboardInterrupt,EOFError):raise SystemExit('\nCancelled. Execution was not authorized.') from None
 except Exception as e:
  message=MESSAGES.get(str(e),'Owner authentication held. No credentials were printed and execution was not authorized.')
  diagnostic=getattr(e,'diagnostic',{})
  if diagnostic:
   safe={'recorded_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'result':str(e) if str(e) in MESSAGES else 'HELD',**diagnostic,'credentials_logged':False}
   try:
    path=SESSIONS/'owner-auth-last-error.json';SESSIONS.mkdir(mode=0o700,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as f:json.dump(safe,f,indent=2);f.write('\n')
   except OSError:pass
   message+='\nDiagnostic: '+json.dumps(diagnostic,sort_keys=True)
  raise SystemExit(message) from None
