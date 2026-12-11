"""Install the generated read-only observer on an original owned cloud terminal.
No PC component, strategy changes, credential copying or broker order calls.
"""
import base64,hashlib,importlib.util,io,json,os,pwd,re,sqlite3,subprocess,time,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value

def install(controller,job,owner):
 from demo_worker import DemoAccount
 from session_authority import private_file
 if os.geteuid()!=0 or os.environ.get('EA_BOT_AUTHORIZATION_MODE')!='authenticated':raise ValueError('PRIVATE_SOURCE_INSTALLER_REQUIRED')
 with sqlite3.connect('file:/var/lib/ea-cloud/engine-enrollment/enrollments.sqlite3?mode=ro',uri=True) as db:
  aliases=[v[0] for v in db.execute("SELECT alias FROM accounts WHERE owner_kind='mentor' AND owner_id=?",[owner['mentor_id']])]
 for source in owner['sources']:
  matches=[]
  for alias in aliases:
   directory=controller.root/alias;cfg=DemoAccount.model_validate_json(private_file(directory/'account.json'))
   if (cfg.login,cfg.server,cfg.role)==(int(source['login']),source['server'],'mentor'):matches.append((alias,directory,cfg))
  if len(matches)!=1:raise ValueError('OWNED_SOURCE_TERMINAL_REQUIRED')
  alias,directory,cfg=matches[0];host=json.loads(private_file(directory/'host.json'));home=Path(host['home'])
  user=pwd.getpwnam('ea-account-'+alias)
  if user.pw_dir!=str(home) or home.stat().st_uid!=user.pw_uid:raise ValueError('SOURCE_OS_ISOLATION_REQUIRED')
  cache=directory/'source-observer.json';saved=json.loads(private_file(cache)) if cache.exists() else {}
  token=saved.get('token')
  if not token:
   tokens=set()
   for include in (home/'terminal/MQL5/Experts').rglob('EACloudBroadcast.mqh'):
    if include.is_symlink() or include.stat().st_size>262144:continue
    match=re.search(r'EAC_TOKEN\s*=\s*"(eacr_[a-f0-9]{64})"',include.read_text(errors='ignore'))
    if match:tokens.add(match.group(1))
   if len(tokens)>1:raise ValueError('SOURCE_CAPTURE_CREDENTIAL_AMBIGUOUS')
   token=next(iter(tokens),None)
  # The signed account-scoped source's fresh heartbeat + exact installed
  # revision allow reuse without another package transaction or SDK initialize.
  startup_file=directory/'source-startup.json'
  startup=json.loads(private_file(startup_file)) if startup_file.is_file() else {}
  healthy=next((o for o in owner.get('sourceObservers',[]) if o.get('source_account')==str(cfg.login) and o.get('source_server')==cfg.server and o.get('revoked_at') is None and o.get('history_healthy') is True and o.get('token_hash')==hashlib.sha256((token or '').encode()).hexdigest() and o.get('last_heartbeat_at') and -5<=time.time()-__import__('datetime').datetime.fromisoformat(o['last_heartbeat_at'].replace('Z','+00:00')).timestamp()<30),None)
  if healthy and token and saved.get('template_revision')==owner.get('sourceTemplateRevision') and saved.get('bot_name')==owner.get('sourceBotName') and startup.get('login')==cfg.login and startup.get('server')==cfg.server and startup.get('expert') and startup.get('symbol') and controller.active(host['terminal_unit']):continue
  artifact=controller.db('source-package',id=job['id'],ownerId=job['owner_id'],sourceLogin=str(cfg.login),sourceServer=cfg.server,**({'existingToken':token} if token else {}))
  raw=base64.b64decode(artifact['packageBase64'],validate=True)
  if len(raw)>1048576:raise ValueError('SOURCE_PACKAGE_TOO_LARGE')
  files={}
  with zipfile.ZipFile(io.BytesIO(raw)) as archive:
   for info in archive.infolist():
    path=Path(info.filename)
    if path.suffix not in ('.mq5','.mqh'):continue
    if info.file_size>1048576 or '..' in path.parts:raise ValueError('INVALID_SOURCE_PACKAGE')
    files[path.name]=archive.read(info)
  mains=[name for name in files if name.endswith('.mq5')]
  if len(mains)!=1 or sum(map(len,files.values()))>2097152:raise ValueError('CAPTURE_SOURCE_REQUIRED')
  digest=hashlib.sha256(b''.join(name.encode()+hashlib.sha256(data).digest() for name,data in sorted(files.items()))).hexdigest()
  expert_dir='EACloudMaster_'+artifact['robotId'].replace('-','')[:16]
  folder=home/'terminal/MQL5/Experts'/expert_dir
  descriptor=dict(protocol='ea-cloud-source-startup-v1',login=cfg.login,server=cfg.server,expert=expert_dir+'\\'+Path(mains[0]).stem,symbol=saved.get('symbol'))
  enrollment=module('source_enrollment',ROOT/'infra/provisioning/engine-enrollment.py')
  saved.update(token=artifact['token'],robotId=artifact['robotId'])
  enrollment.atomic(cache,saved) # Recoverable before any compiler/service action.
  startup_path=directory/'source-startup.json'
  startup=json.loads(private_file(startup_path)) if startup_path.is_file() else {}
  if artifact.get('alreadyHealthy') is True and saved.get('digest')==digest and controller.active(host['terminal_unit']) and startup.get('symbol') and startup.get('expert')==descriptor['expert'] and (startup.get('login'),startup.get('server'))==(cfg.login,cfg.server):
   saved.update(template_revision=artifact.get('templateRevision'),bot_name=artifact.get('botName'));enrollment.atomic(cache,saved);continue
  proof=module('source_cold_proof',ROOT/'infra/provisioning/production-execution-policy.py').cold_proof(alias,cfg)
  if proof.get('automated_trading_enabled') is not False:raise ValueError('READONLY_SOURCE_TERMINAL_REQUIRED')
  # Bind a cold/changed observer to actual broker identity before any installation.
  descriptor['symbol']=proof.get('contract',{}).get('symbol')
  if not descriptor['symbol']:raise ValueError('VERIFIED_SOURCE_CHART_REQUIRED')
  folder.mkdir(mode=0o700,parents=True,exist_ok=True)
  if folder.is_symlink() or not folder.resolve().is_relative_to(home.resolve()):raise ValueError('OWNED_SOURCE_PATH_REQUIRED')
  os.chown(folder,user.pw_uid,user.pw_gid)
  for name,data in files.items():
   target=folder/name
   if target.is_symlink():raise ValueError('OWNED_SOURCE_PATH_REQUIRED')
   target.write_bytes(data);target.chmod(0o600);os.chown(target,user.pw_uid,user.pw_gid)
  source=folder/mains[0];binary=source.with_suffix('.ex5');log=folder/'compile.log'
  if binary.exists():binary.unlink() # Only our generated obsolete build artifact.
  win=lambda p:'Z:'+str(p).replace('/','\\')
  runtime=Path('/var/lib/ea-cloud/private-provisioner')/(alias+'-runtime.env')
  if not runtime.is_file():runtime=Path('/etc/ea-cloud/accounts')/alias/'runtime.env'
  values=dict(line.split('=',1) for line in runtime.read_text().splitlines() if '=' in line and not line.startswith('#'))
  env=['runuser','-u',user.pw_name,'--','env','HOME='+str(home),'WINEPREFIX='+str(home/'wine'),'DISPLAY='+values['DISPLAY'].strip('"\''),'XAUTHORITY='+str(home/'.Xauthority'),'WINEDEBUG=-all','/opt/wine-stable/bin/wine']
  # Match the original account's Wine namespace. The root consumer retains
  # PrivateTmp; only this isolated compiler process sees the shared account server.
  compile_unit='ea-source-compile-'+alias+'-'+__import__('secrets').token_hex(4)
  controller.command(['systemd-run','--quiet','--wait','--collect','--unit='+compile_unit,'-p','PrivateTmp=no','-p','NoNewPrivileges=yes','-p','ProtectSystem=strict','-p','ProtectHome=yes','-p','ReadWritePaths='+str(home)+' /tmp',*env,str(home/'terminal/metaeditor64.exe'),'/compile:'+win(source),'/log:'+win(log)],timeout=75)
  deadline=time.monotonic()+30
  while not binary.is_file() and time.monotonic()<deadline:time.sleep(.25)
  if not binary.is_file() or not log.is_file():raise ValueError('CAPTURE_OBSERVER_COMPILE_FAILED')
  compilation=log.read_bytes().decode('utf-16',errors='replace')
  if not re.search(r'Result:\s*0 errors,\s*0 warnings',compilation):raise ValueError('CAPTURE_OBSERVER_COMPILE_FAILED')
  enrollment.atomic(directory/'source-startup.json',descriptor)
  unit=host['terminal_unit']
  if not re.fullmatch(r'[a-zA-Z0-9@_.-]+\.service',unit):raise ValueError('BOUND_SOURCE_SERVICE_REQUIRED')
  drop=Path('/etc/systemd/system')/(unit+'.d');drop.mkdir(exist_ok=True)
  override=drop/'90-cloud-source.conf';previous_override=override.read_bytes() if override.exists() else None
  override.write_text('[Service]\nLoadCredential=source-startup.json:'+str(directory/'source-startup.json')+'\nExecStart=\nExecStart=/usr/bin/python3 '+str(ROOT/'infra/linux/supervise-portable-terminal.py')+'\n')
  controller.command(['systemctl','daemon-reload'])
  controller.command(['systemctl','stop',host['readonly_unit']])
  try:
   controller.command(['systemctl','restart',unit],timeout=75)
   if not artifact.get('alreadyHealthy'):
    authority=module('source_permission_authority',ROOT/'vps-mt5-service/source_permission_authority.py')
    authority.configure_in_service(directory,home)
  except Exception:
   if previous_override is None:override.unlink(missing_ok=True)
   else:override.write_bytes(previous_override)
   controller.command(['systemctl','daemon-reload'])
   controller.command(['systemctl','restart',unit],timeout=75)
   raise
  finally:controller.command(['systemctl','start',host['readonly_unit']])
  # Final readiness is checked from the authenticated source heartbeat by the
  # host's activate-source action after the follower is actually ready.
  saved.update(digest=digest,installed_at=time.time(),symbol=descriptor['symbol'],financial_orders=0,template_revision=artifact.get('templateRevision'),bot_name=artifact.get('botName'))
  enrollment.atomic(cache,saved)
 return {'sources_installed':len(owner['sources']),'financial_orders':0}
