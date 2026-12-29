#!/usr/bin/env python3
"""Approved-slot MT5 read-only worker creator. Disabled CLI; tests inject every host operation.
Uses sanitized, manifest-pinned images and pre-authorized isolated OS identities.
Never copies an existing account/prefix and never accepts paths/commands from the API.
"""
import fcntl,hashlib,json,os,re,secrets,shutil,sqlite3,stat,subprocess,sys,time,socket
from pathlib import Path

def require(v):
 if not v:raise RuntimeError('WORKER_CREATION_HELD')
def sha(p):
 with Path(p).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)
def save(p,value):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'w') as stream:stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
 parent=os.open(Path(p).parent,os.O_RDONLY)
 try:os.fsync(parent)
 finally:os.close(parent)
def validate(v):
 require(set(v)=={'requestId','ownerKind','ownerId','broker','login','server','password','role','accountMode','executionEnabled'})
 require(type(v['requestId']) is str and re.fullmatch('[0-9a-fA-F-]{36}',v['requestId']) and type(v['ownerId']) is int and v['ownerId']>0)
 require(v['ownerKind'] in ('client','mentor') and v['role']==('client' if v['ownerKind']=='client' else 'mentor'))
 require(v['broker'] in ('justmarkets','deriv','exness','xm','rcg','puprime') and v['accountMode'] in ('demo','live','auto') and v['executionEnabled'] is False)
 require(type(v['login']) is str and re.fullmatch('[1-9][0-9]*',v['login']) and int(v['login'])<=9007199254740991)
 require(type(v['server']) is str and 0<len(v['server'])<=256 and v['server']==v['server'].strip() and not any(ord(c)<32 or ord(c)==127 for c in v['server']))
 require(type(v['password']) is str and 0<len(v['password'])<=1024 and not any(ord(c)<32 or ord(c)==127 for c in v['password']))

def inspect_image(root,manifest):
 root=Path(root);require(root.is_dir() and not root.is_symlink())
 actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}
 require(actual==set(manifest) and all(not p.is_symlink() for p in root.rglob('*')))
 for name,h in manifest.items():
  p=Path(name);require(not p.is_absolute() and '..' not in p.parts and sha(root/p)==h)
 require({'python/python.exe','terminal/terminal64.exe'}.issubset(manifest))
 # Hash allowlist must be an independently reviewed sanitized image, not a known account home.

def verify_proof(proof,login,server,mode):
 require(all(proof.get(k) is True for k in ('success','read_only','initialized','identity_verified','portable_paths_verified','connected','positions_read_verified','orders_read_verified')))
 require(proof.get('automated_trading_enabled') is False and proof.get('execution_enabled') is False and type(proof.get('financial_trades')) is int and proof['financial_trades']==0)
 require(proof.get('account',{}).get('login')==login and proof['account'].get('server')==server and proof['account'].get('mode')==mode)

class Driver:
 def __init__(self,config,host):
  self.config=config;self.host=host;self.root=Path(config['state_root'])
  require(self.root.is_dir() and not self.root.is_symlink() and self.root.resolve()==self.root.absolute() and self.root.stat().st_uid==os.geteuid() and self.root.stat().st_mode&0o077==0)
 def db(self):
  path=self.root/'allocations.sqlite3';require(not path.is_symlink())
  db=sqlite3.connect(path,timeout=1);os.chmod(path,0o600);db.execute('PRAGMA synchronous=FULL')
  db.executescript('CREATE TABLE IF NOT EXISTS allocations(request TEXT PRIMARY KEY,account TEXT UNIQUE,owner TEXT,slot TEXT UNIQUE,state TEXT);CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,request TEXT,event TEXT,observed REAL);CREATE TABLE IF NOT EXISTS runtime_slots(id TEXT PRIMARY KEY,config TEXT NOT NULL);')
  return db
 def slot(self,identifier):
  declared=next((s for s in self.config['slots'] if s['id']==identifier),None)
  if declared:return declared
  with self.db() as db:row=db.execute('SELECT config FROM runtime_slots WHERE id=?',(identifier,)).fetchone()
  require(row is not None);return json.loads(row[0])
 def gate(self):
  require(self.config.get('enabled') is True and len(self.config['stops'])==2 and (self.config.get('isolated_readonly_provisioning') is True or all(Path(p).is_file() for p in self.config['stops'])))
 def static_registry(self):
  registry=Path(self.config['existing_registry']);meta=registry.lstat()
  require(str(registry)=='/etc/ea-cloud/readonly-relay/registry.json' and stat.S_ISREG(meta.st_mode) and meta.st_uid==0 and meta.st_mode&0o077==0)
  return json.loads(registry.read_text())['accounts']
 def verify_no_allocation(self,request_id,login,server):
  require(re.fullmatch(r'[1-9][0-9]*',login) and int(login)<=9007199254740991)
  require(type(server) is str and 0<len(server)<=256 and server==server.strip())
  account=hashlib.sha256(canonical([login,server]).encode()).hexdigest()
  alias='ss-'+account[:18]
  # The live root ledger must exist; an empty replacement is not evidence.
  ledger=(self.root/'allocations.sqlite3').lstat()
  require(stat.S_ISREG(ledger.st_mode) and ledger.st_uid==os.geteuid() and ledger.st_mode&0o077==0)
  lock=os.open(self.root/'allocator.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
  try:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   with sqlite3.connect(f"file:{self.root/'allocations.sqlite3'}?mode=ro",uri=True,timeout=1) as db:
    require(not db.execute('SELECT 1 FROM allocations WHERE request=? OR account=? OR slot=?',(request_id,account,alias)).fetchone())
    require(not db.execute('SELECT 1 FROM audit WHERE request=?',(request_id,)).fetchone())
   require(not any(str(row['login'])==login and row['server']==server for row in self.static_registry()))
   for path in self.root.glob('*-enrollment.json'):
    meta=path.lstat()
    require(stat.S_ISREG(meta.st_mode) and meta.st_uid==os.geteuid() and meta.st_mode&0o077==0)
    row=json.loads(path.read_text())
    require(row['requestId']!=request_id and (str(row['login'])!=login or row['server']!=server))
   for path in [Path(self.config['accounts_root'])/alias,*(self.root/(alias+suffix) for suffix in ('-credentials','-runtime.env','-enrollment.json'))]:
    require(not os.path.lexists(path))
   require(self.host.inactive_alias(alias))
   fence=self.root/(request_id+'.allocation-sealed.json')
   if os.path.lexists(fence):
    meta=fence.lstat()
    require(stat.S_ISREG(meta.st_mode) and meta.st_uid==os.geteuid() and meta.st_mode&0o077==0)
    require(json.loads(fence.read_text())=={'account':account})
   else:save(fence,{'account':account})
  finally:os.close(lock)
 def create(self,v):
  validate(v);self.gate();require(v['accountMode'] in ('demo','auto') or self.config.get('allow_live_readonly') is True);owner=[v['ownerKind'],v['ownerId']]
  registry=self.config.get('existing_registry')
  if registry is not None:
   path=Path(registry);meta=path.lstat()
   require(str(path)=='/etc/ea-cloud/readonly-relay/registry.json' and stat.S_ISREG(meta.st_mode) and meta.st_uid==0 and meta.st_mode&0o077==0)
   existing=json.loads(path.read_text())
   if any(str(row.get('login'))==v['login'] and row.get('server')==v['server'] for row in existing['accounts']):raise RuntimeError('ACCOUNT_ALREADY_BOUND')
  account=hashlib.sha256(canonical([v['login'],v['server']]).encode()).hexdigest()
  lock=os.open(self.root/'allocator.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
  try:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   require(not os.path.lexists(self.root/(v['requestId']+'.allocation-sealed.json')))
   with self.db() as db:
    existing=db.execute('SELECT owner,state FROM allocations WHERE request=?',(v['requestId'],)).fetchone()
    # No replay/recovery by rerunning driver, even if prior host action may have completed.
    require(existing is None)
    retained=db.execute('SELECT request,owner,slot,state FROM allocations WHERE account=?',(account,)).fetchone()
    if retained:return self.reconnect_stopped(v,account,retained)
    used={x[0] for x in db.execute('SELECT slot FROM allocations')}
    candidates=[s for s in self.config['slots'] if s['id'] not in used and s['broker']==v['broker']]
    if candidates:slot=candidates[0]
    else:
     template=self.config.get('dynamic_images',{}).get(v['broker'])
     require(template is not None and hasattr(self.host,'allocate_slot'))
     require({'terminal/Config/servers.dat','terminal/MetaEditor64.exe'}.issubset(template['manifest']))
     inspect_image(Path(template['image']),template['manifest'])
     alias='ss-'+account[:18]
     previous=db.execute('SELECT config FROM runtime_slots WHERE id=?',(alias,)).fetchone()
     slot=json.loads(previous[0]) if previous else self.host.allocate_slot(v,template)
     require(slot['id']==alias and slot['id'] not in used and slot['broker']==v['broker'])
     if not previous:db.execute('INSERT INTO runtime_slots VALUES(?,?)',(slot['id'],canonical(slot)))
    require(type(slot.get('servers')) is list and (v['server'] in slot['servers'] or slot.get('discover_server') is True))
    require(re.fullmatch('ss-[a-z0-9]{1,20}',slot['id']) and type(slot['uid']) is int and slot['uid']>0 and type(slot['gid']) is int and slot['gid']>0)
    require(type(slot['port']) is int and 1024<=slot['port']<=65535 and type(slot['display']) is int and 100<=slot['display']<=65535)
    require(len({s['id'] for s in self.config['slots']})==len(self.config['slots']))
    for field in ('uid','port','display','home'):
     require(len({s[field] for s in self.config['slots']})==len(self.config['slots']))
    image=Path(slot['image']);home=Path(slot['home']);require(not home.exists() and not home.is_symlink())
    for suffix in ('-credentials','-runtime.env','-enrollment.json'):
     require(not os.path.lexists(self.root/(slot['id']+suffix)))
    inspect_image(image,slot['manifest']);self.host.verify_slot(slot)
    db.execute("INSERT INTO allocations VALUES(?,?,?,?,'reserved')",(v['requestId'],account,canonical(owner),slot['id']))
    db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(v['requestId'],'reserved',time.time()));db.commit()
   try:
    self.gate();shutil.copytree(image,home,symlinks=False);os.chmod(home,0o700)
    secrets_dir=self.root/(slot['id']+'-credentials');secrets_dir.mkdir(mode=0o700)
    cfg={'broker':v['broker'],'login':int(v['login']),'server':v['server'],'role':v['role'],'account_mode':v['accountMode'],'allow_live_readonly':self.config.get('allow_live_readonly') is True,'enabled':False,'execution_approved':False,'terminal_path':'Z:'+str(home/'terminal/terminal64.exe').replace('/','\\'),'journal_path':'Z:'+str(home/'readonly-unused.sqlite3').replace('/','\\')}
    token=secrets.token_urlsafe(48)
    # systemd encrypted credentials at rest. Only transient private stdin carries plaintext.
    for name,value in [('account.json',canonical(cfg)),('broker-password',v['password']),('api-token',token),('terminal-login.ini','[Common]\nLogin='+v['login']+'\nServer='+v['server']+'\nPassword='+v['password']+'\nKeepPrivate=0\n[Experts]\nEnabled=0\nAllowLiveTrading=0\nAllowDllImport=0\n')]:
     self.host.encrypt(name,value,secrets_dir/name)
    self.host.prepare(slot)
    return self.start_verify(v,slot,cfg,token,secrets_dir)
   except BaseException:
    # Stop only our allowlisted new units. Keep encrypted state/audit for reconciliation.
    stopped=False
    try:self.host.stop(slot);stopped=True
    except Exception:pass
    with self.db() as db:
     db.execute("UPDATE allocations SET state='held' WHERE request=?",(v['requestId'],));db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(v['requestId'],'held_stopped' if stopped else 'held_shutdown_uncertain',time.time()))
    raise RuntimeError('WORKER_CREATION_HELD') from None
  finally:os.close(lock)
 def start_verify(self,v,slot,cfg,token,secrets_dir):
  owner=[v['ownerKind'],v['ownerId']]
  self.gate();self.host.start(slot,secrets_dir)
  proof=self.host.snapshot(slot,token)
  actual=proof.get('account',{}).get('mode')
  require(actual in ('demo','live') and (v['accountMode']=='auto' or actual==v['accountMode']) and (actual!='live' or self.config.get('allow_live_readonly') is True))
  verify_proof(proof,int(v['login']),v['server'],actual)
  if v['accountMode']=='auto':
   cfg['account_mode']=actual
   updated=secrets_dir/'account-mode.json';self.host.encrypt('account.json',canonical(cfg),updated);os.replace(updated,secrets_dir/'account.json')
  # Private descriptor, not a claim that the existing static relay hot-reloaded.
  save(self.root/(slot['id']+'-enrollment.json'),{'requestId':v['requestId'],'owner':owner,'slot':slot['id'],'broker':v['broker'],'login':int(v['login']),'server':v['server'],'role':v['role'],'url':'http://127.0.0.1:'+str(slot['port']),'credentials':str(secrets_dir),'executionEnabled':False,'accountMode':actual})
  self.host.persist(slot,True)
  with self.db() as db:
   db.execute("UPDATE allocations SET state='verified_readonly' WHERE request=?",(v['requestId'],));db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(v['requestId'],'verified_readonly',time.time()))
  return {'state':'verified_readonly','slot':slot['id'],'executionEnabled':False}
 def reconnect_stopped(self,v,account,retained):
  # Called only under the allocator lock by a NEW owner-authenticated intent.
  # Never recover verified accounts, active sessions, different owners or unknown
  # stop outcomes. The original request stays fenced/audited, not replayed.
  old_id,owner,slot_id,state=retained
  if owner!=canonical([v['ownerKind'],v['ownerId']]) or state!='stopped_retained':raise RuntimeError('ACCOUNT_ALREADY_BOUND')
  slot=self.slot(slot_id);home=Path(slot['home']);credentials=self.root/(slot_id+'-credentials')
  if os.path.lexists(self.root/(slot_id+'-enrollment.json')) or not (home/'.runtime-prepared').is_file() or not self.host.inactive(slot):raise RuntimeError('ACCOUNT_ALREADY_BOUND')
  cfg=json.loads(self.host.decrypt('account.json',credentials/'account.json'))
  require(cfg.get('enabled') is False and cfg.get('execution_approved') is False)
  require((str(cfg['login']),cfg['server'],cfg['broker'],cfg['role'])==(v['login'],v['server'],v['broker'],v['role']))
  self.host.verify_slot(slot);self.gate()
  history=self.root/(slot_id+'-credential-history');history.mkdir(mode=0o700,exist_ok=True)
  require(not history.is_symlink() and history.stat().st_uid==os.geteuid() and history.stat().st_mode&0o077==0)
  backup=history/old_id
  if backup.exists():
   require(not backup.is_symlink() and {p.name for p in backup.iterdir()}=={p.name for p in credentials.iterdir()})
   require(all(p.is_file() and not p.is_symlink() and p.read_bytes()==(credentials/p.name).read_bytes() for p in backup.iterdir()))
  else:shutil.copytree(credentials,backup);os.chmod(backup,0o700)
  fence=self.root/(old_id+'.allocation-sealed.json')
  if os.path.lexists(fence):require(not fence.is_symlink() and json.loads(fence.read_text())=={'account':account})
  else:save(fence,{'account':account})
  with self.db() as db:
   changed=db.execute("UPDATE allocations SET request=?,state='reserved' WHERE request=? AND owner=? AND state='stopped_retained'",(v['requestId'],old_id,owner))
   require(changed.rowcount==1)
   db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(old_id,'fresh_owner_reauthentication_superseded',time.time()))
   db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(v['requestId'],'fresh_owner_reauthentication_started',time.time()))
  try:
   cfg['account_mode']=v['accountMode']
   token=secrets.token_urlsafe(48)
   ini='[Common]\nLogin='+v['login']+'\nServer='+v['server']+'\nPassword='+v['password']+'\nKeepPrivate=0\n[Experts]\nEnabled=0\nAllowLiveTrading=0\nAllowDllImport=0\n'
   for name,value in [('account.json',canonical(cfg)),('broker-password',v['password']),('api-token',token),('terminal-login.ini',ini)]:
    scratch=credentials/(name+'.new-'+v['requestId']);self.host.encrypt(name,value,scratch);os.replace(scratch,credentials/name)
   return self.start_verify(v,slot,cfg,token,credentials)
  except BaseException:
   stopped=False
   try:self.host.stop(slot);stopped=self.host.inactive(slot)
   except Exception:pass
   with self.db() as db:
    db.execute("UPDATE allocations SET state=? WHERE request=?",('stopped_retained' if stopped else 'held',v['requestId']))
    db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(v['requestId'],'fresh_owner_reauthentication_failed',time.time()))
   raise RuntimeError('WORKER_CREATION_HELD') from None
 def verify_retained(self,request_id):
  # Explicit root reconciliation of a previously verified descriptor. This never
  # starts/rebuilds/reallocates a worker or retries a claimed provisioning job.
  self.gate();lock=os.open(self.root/'allocator.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
  try:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   with self.db() as db:
    row=db.execute('SELECT account,owner,slot,state FROM allocations WHERE request=?',(request_id,)).fetchone()
    require(row and row[3]=='stopped_retained')
   slot=self.slot(row[2]);path=self.root/(slot['id']+'-enrollment.json');meta=path.lstat()
   require(stat.S_ISREG(meta.st_mode) and meta.st_uid==os.geteuid() and meta.st_mode&0o077==0)
   descriptor=json.loads(path.read_text());owner=json.loads(row[1]);require(descriptor['requestId']==request_id and descriptor['slot']==slot['id'] and descriptor['owner']==owner and descriptor['executionEnabled'] is False)
   credentials=self.root/(slot['id']+'-credentials');require(descriptor['credentials']==str(credentials))
   cfg=json.loads(self.host.decrypt('account.json',credentials/'account.json'));token=self.host.decrypt('api-token',credentials/'api-token')
   require(cfg['enabled'] is False and cfg['execution_approved'] is False and cfg['role']==owner[0] and cfg['broker']==slot['broker'] and cfg['login']==descriptor['login'] and cfg['server']==descriptor['server'] and (cfg['server'] in slot['servers'] or slot.get('discover_server') is True))
   require(cfg['account_mode']==descriptor['accountMode'] and (cfg['account_mode']=='demo' or self.config.get('allow_live_readonly') is True))
   require(hashlib.sha256(canonical([str(cfg['login']),cfg['server']]).encode()).hexdigest()==row[0])
   registry=self.config.get('existing_registry')
   if registry is not None:
    registry_path=Path(registry);meta=registry_path.lstat();require(str(registry_path)=='/etc/ea-cloud/readonly-relay/registry.json' and stat.S_ISREG(meta.st_mode) and meta.st_uid==0 and meta.st_mode&0o077==0)
    require(not any(str(item.get('login'))==str(cfg['login']) and item.get('server')==cfg['server'] for item in json.loads(registry_path.read_text())['accounts']))
   with self.db() as db:
    db.execute("UPDATE allocations SET state='reserved' WHERE request=?",(request_id,));db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(request_id,'operator_reverification_started',time.time()))
   try:
    self.gate();verify_proof(self.host.snapshot(slot,token),cfg['login'],cfg['server'],cfg['account_mode'])
    self.host.persist(slot,True)
    with self.db() as db:
     db.execute("UPDATE allocations SET state='verified_readonly' WHERE request=?",(request_id,));db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(request_id,'operator_reverified_readonly',time.time()))
   except BaseException:
    try:self.host.stop(slot)
    finally:
     with self.db() as db:
      db.execute("UPDATE allocations SET state='held' WHERE request=?",(request_id,));db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(request_id,'operator_reverification_held',time.time()))
    raise RuntimeError('WORKER_REVERIFICATION_HELD') from None
   return {'state':'verified_readonly','executionEnabled':False}
  finally:os.close(lock)
 def cleanup(self,request_id):
  # Explicit maintenance only; no automatic cleanup of uncertain allocation or registry.
  with self.db() as db:row=db.execute('SELECT slot,state FROM allocations WHERE request=?',(request_id,)).fetchone()
  require(row and row[1] in ('reserved','held','verified_readonly','stopped_retained'))
  slot=self.slot(row[0]);self.host.stop(slot);require(self.host.inactive(slot))
  # Retain homes/credentials until authenticated relay removal and retention approval.
  with self.db() as db:
   db.execute("UPDATE allocations SET state='stopped_retained' WHERE request=?",(request_id,));db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(request_id,'stopped_retained',time.time()))
  return {'state':'stopped_retained','resourcesDeleted':False}

class SystemdHost:
 """Deployment-only host port. Unit names, users and images are operator-approved."""
 def __init__(self,config):self.config=config
 def run(self,args,data=None,timeout=6):
  return subprocess.run(args,input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=timeout,check=True).stdout
 def allocate_slot(self,v,template):
  import pwd
  alias='ss-'+hashlib.sha256(canonical([v['login'],v['server']]).encode()).hexdigest()[:18]
  home=Path(self.config['accounts_root'])/alias
  require(not home.exists())
  image=Path(template['image']);image_bytes=sum(p.stat().st_size for p in image.rglob('*') if p.is_file())
  # Admission uses physical resources, never an account-count quota.
  import importlib.util
  spec=importlib.util.spec_from_file_location('ea_resource_admission',Path(__file__).with_name('resource-admission.py'))
  admission=importlib.util.module_from_spec(spec);spec.loader.exec_module(admission)
  # Wine first boot materializes Windows support files beyond the clean image.
  # Keep the management reserve AFTER that growth, not just after copying images.
  growth=max(2*1024**3,int(self.config.get('wine_bootstrap_growth_bytes',2*1024**3)))
  resources=admission.snapshot(home.parent,image_bytes,self.config,growth_bytes=growth)
  # Before identity creation or allocation: a held request never evicts an account.
  if not resources['admit_new_account']:
   raise RuntimeError('RESOURCE_CAPACITY_HELD: '+','.join(resources['reasons']))
  used_ports={s['port'] for s in self.config.get('slots',[])}
  with sqlite3.connect(Path(self.config['state_root'])/'allocations.sqlite3') as db:
   for row in db.execute('SELECT config FROM runtime_slots'):used_ports.add(json.loads(row[0])['port'])
  port=None
  for candidate in range(10000,65536):
   if candidate in used_ports:continue
   with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as probe:
    try:probe.bind(('127.0.0.1',candidate));port=candidate;break
    except OSError:continue
  require(port is not None)
  taken={s['display'] for s in self.config.get('slots',[])}
  with sqlite3.connect(Path(self.config['state_root'])/'allocations.sqlite3') as db:
   for row in db.execute('SELECT config FROM runtime_slots'):taken.add(json.loads(row[0])['display'])
  display=next((x for x in range(100,65536) if x not in taken and not Path('/tmp/.X11-unix/X'+str(x)).exists() and not Path('/tmp/.X'+str(x)+'-lock').exists()),None)
  require(display is not None)
  try:user=pwd.getpwnam('ea-account-'+alias)
  except KeyError:
   self.run(['/usr/bin/systemctl','start','ea-account-identity@'+alias+'.service'],timeout=20);user=pwd.getpwnam('ea-account-'+alias)
  require(user.pw_dir==str(home) and user.pw_uid!=0)
  return dict(id=alias,broker=v['broker'],servers=[],discover_server=True,uid=user.pw_uid,gid=user.pw_gid,port=port,display=display,home=str(home),image=str(image),manifest=template['manifest'])
 def verify_slot(self,s):
  import pwd
  user=pwd.getpwuid(s['uid']);require(user.pw_name=='ea-account-'+s['id'] and user.pw_gid==s['gid'])
  parent=Path(self.config['accounts_root']);meta=parent.stat()
  require(meta.st_uid==0 and meta.st_mode&0o777==0o711 and not parent.is_symlink())
  require(Path(s['home']).parent.resolve()==parent.resolve())
  require(self.config['state_root']=='/var/lib/ea-cloud/private-provisioner' and self.config['accounts_root']=='/var/lib/ea-cloud/selfservice-accounts')
  require(Path(s['home'])==Path(self.config['accounts_root'])/s['id'])
  require(Path(s['image']).resolve().is_relative_to(Path(self.config['images_root']).resolve()))
 def encrypt(self,name,value,path):
  result=self.run(['/usr/bin/systemd-creds','encrypt','--name='+name,'-','-'],value.encode())
  fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
  with os.fdopen(fd,'wb') as f:f.write(result);f.flush();os.fsync(f.fileno())
 def decrypt(self,name,path):
  meta=Path(path).lstat();require(stat.S_ISREG(meta.st_mode) and meta.st_uid==0 and meta.st_mode&0o077==0)
  return self.run(['/usr/bin/systemd-creds','decrypt','--name='+name,str(path),'-']).decode().rstrip('\r\n')
 def prepare(self,s):
  runtime=Path(self.config['state_root'])/(s['id']+'-runtime.env')
  home=str(Path(s['home']));require(not any(c in home for c in '\r\n\" '))
  text='HOME='+home+'\nWINEPREFIX='+home+'/wine\nDISPLAY=:'+str(s['display'])+'\nAPI_PORT='+str(s['port'])+'\nWINEDEBUG=-all\nWINEDLLOVERRIDES=mscoree,mshtml,winemenubuilder.exe=\n'
  fd=os.open(runtime,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
  with os.fdopen(fd,'w') as f:f.write(text);f.flush();os.fsync(f.fileno())
  self.run(['/usr/bin/xauth','-f',home+'/.Xauthority'],('add :'+str(s['display'])+' . '+secrets.token_hex(16)+'\n').encode())
  for p in [Path(s['home']),*Path(s['home']).rglob('*')]:os.chown(p,s['uid'],s['gid'])
 def start(self,s,credentials):
  # Pre-reviewed templates read encrypted credentials from fixed operator config roots.
  # The config validator must match those roots to this driver's credential directory.
  self.run(['/usr/bin/systemctl','start','ea-selfservice-display@'+s['id']+'.service'])
  deadline=time.monotonic()+5
  display=Path('/tmp/.X11-unix/X'+str(s['display']))
  while True:
   try:
    meta=display.stat()
    if stat.S_ISSOCK(meta.st_mode) and meta.st_uid==s['uid']:break
   except FileNotFoundError:pass
   require(time.monotonic()<deadline);time.sleep(.1)
  self.run(['/usr/bin/systemctl','start','ea-selfservice-bootstrap@'+s['id']+'.service'],timeout=185)
  self.run(['/usr/bin/systemctl','start','ea-selfservice-terminal@'+s['id']+'.service'],timeout=65)
  self.run(['/usr/bin/systemctl','start','ea-selfservice-readonly@'+s['id']+'.service'])
 def persist(self,s,enabled):
  require(re.fullmatch('ss-[a-z0-9]{1,20}',s['id']))
  unit='ea-selfservice-readonly@'+s['id']+'.service'
  self.run(['/usr/bin/systemctl','add-wants','ea-demo-status.target',unit] if enabled else ['/usr/bin/systemctl','disable',unit])
 def stop(self,s):
  active=subprocess.run(['/usr/bin/systemctl','is-active','ea-engine-worker@'+s['id']+'.service'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=3)
  require(active.returncode in (3,4) and active.stdout.strip() in ('inactive','failed','unknown'))
  self.persist(s,False)
  self.run(['/usr/bin/systemctl','stop','ea-selfservice-readonly@'+s['id']+'.service','ea-selfservice-terminal@'+s['id']+'.service','ea-selfservice-bootstrap@'+s['id']+'.service','ea-selfservice-display@'+s['id']+'.service'],timeout=35)
 def inactive(self,s):
  for name in ('readonly','terminal','bootstrap','display'):
   value=self.run(['/usr/bin/systemctl','show','--property=ActiveState','--value','ea-selfservice-'+name+'@'+s['id']+'.service']).decode().strip()
   if value not in ('inactive','failed'):return False
  result=subprocess.run(['/usr/bin/pgrep','-u',str(s['uid'])],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=2)
  return result.returncode==1
 def inactive_alias(self,alias):
  import pwd
  for unit in [*('ea-selfservice-'+name for name in ('readonly','terminal','bootstrap','display')),'ea-engine-worker']:
   state=self.run(['/usr/bin/systemctl','show','--property=ActiveState','--value',unit+'@'+alias+'.service']).decode().strip()
   if state not in ('inactive','failed'):return False
  try:uid=pwd.getpwnam('ea-account-'+alias).pw_uid
  except KeyError:return True
  return subprocess.run(['/usr/bin/pgrep','-u',str(uid)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=2).returncode==1
 def snapshot(self,s,token):
  import urllib.request,urllib.error
  class NoRedirect(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,*a,**kw):return None
  opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect)
  request=urllib.request.Request('http://127.0.0.1:'+str(s['port'])+'/v1/read-only-snapshot',headers={'Authorization':'Bearer '+token})
  deadline=time.monotonic()+75
  while True:
   require(self.config.get('isolated_readonly_provisioning') is True or all(Path(p).is_file() for p in self.config['stops']))
   remaining=deadline-time.monotonic();require(remaining>0)
   try:
    with opener.open(request,timeout=min(17,remaining)) as response:
     raw=response.read(32769);require(len(raw)<=32768 and response.status==200);return json.loads(raw)
   except (OSError,TimeoutError) as error:
    if isinstance(error,urllib.error.HTTPError):
     # Allowlisted scalar evidence only. Never retain arbitrary worker messages,
     # account fields, HTTP headers or credentials from a failed response.
     diagnostic={'observed':time.time(),'http_status':error.code}
     try:
      raw=error.read(4097);body=json.loads(raw) if len(raw)<=4096 else {}
      for key in ('initialized','identity_verified','portable_paths_verified','connected'):
       if type(body.get(key)) is bool:diagnostic[key]=body[key]
      if type(body.get('sdk_error_code')) is int and -2147483648<=body['sdk_error_code']<=2147483647:diagnostic['sdk_error_code']=body['sdk_error_code']
     except (ValueError,OSError):pass
     path=Path(self.config['state_root'])/(s['id']+'-startup.ndjson')
     fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_APPEND|os.O_NOFOLLOW,0o600)
     with os.fdopen(fd,'w') as stream:
      meta=os.fstat(stream.fileno());require(stat.S_ISREG(meta.st_mode) and meta.st_uid==os.geteuid() and meta.st_mode&0o077==0)
      if meta.st_size<32768:stream.write(canonical(diagnostic)+'\n');stream.flush();os.fsync(stream.fileno())
    if time.monotonic()>=deadline:raise RuntimeError('WORKER_STARTUP_UNAVAILABLE') from None
    time.sleep(min(1,max(0,deadline-time.monotonic())))

def creation_failure_exit(driver,request_id,error):
 # The durable allocation ledger is the authority, never a guessed failure text.
 with driver.db() as db:allocated=db.execute('SELECT 1 FROM allocations WHERE request=?',(request_id,)).fetchone()
 if allocated is not None:return 70
 if str(error).startswith('RESOURCE_CAPACITY_HELD:'):return 75
 if str(error)=='ACCOUNT_ALREADY_BOUND':return 73
 return 78

def main():
 require(os.geteuid()==0)
 # Root-owned config enabled=false by default; service executable hash is separately pinned.
 config_path=Path('/etc/ea-cloud/private-provisioner/worker-driver.json');meta=config_path.lstat()
 require(stat.S_ISREG(meta.st_mode) and meta.st_uid==0 and meta.st_mode&0o077==0)
 config=json.loads(config_path.read_text());raw=sys.stdin.buffer.read(8193);require(len(raw)<=8192)
 driver=Driver(config,SystemdHost(config))
 if len(sys.argv)==3 and sys.argv[1]=='--verify-no-allocation':
  require(re.fullmatch(r'[0-9a-fA-F-]{36}',sys.argv[2]))
  identity=json.loads(raw);require(set(identity)=={'login','server'})
  driver.verify_no_allocation(sys.argv[2],identity['login'],identity['server']);return
 if len(sys.argv)==3 and sys.argv[1]=='--verify-retained':
  require(re.fullmatch('[0-9a-fA-F-]{36}',sys.argv[2]));driver.verify_retained(sys.argv[2]);return
 if len(sys.argv)==3 and sys.argv[1]=='--stop-retain':
  require(re.fullmatch('[0-9a-fA-F-]{36}',sys.argv[2]));driver.cleanup(sys.argv[2]);return
 require(len(sys.argv)==1);request=json.loads(raw);validate(request)
 try:driver.create(request)
 except RuntimeError as error:
  # These exit codes are proof of failure BEFORE any terminal/credentials were
  # allocated, not a guess about an unknown broker outcome. Never replay a row.
  raise SystemExit(creation_failure_exit(driver,request['requestId'],error))

if __name__=='__main__':
 try:main()
 except SystemExit:raise
 except BaseException:sys.exit(70) # Never print request, credentials or vendor diagnostics.
