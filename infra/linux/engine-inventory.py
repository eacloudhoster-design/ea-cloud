#!/usr/bin/env python3
"""Root read-only inventory. No SDK, process mutation or credentials in output."""
import datetime,json,os,sqlite3,subprocess,time,tempfile,re,hashlib,hmac
from pathlib import Path

def owned_journal(path,alias,base=Path('/var/lib/ea-cloud/accounts')):
 if not re.fullmatch(r'[a-zA-Z0-9_-]+',alias):return None
 try:
  resolved=Path(path).resolve(strict=True)
  return resolved if resolved.is_file() and resolved.is_relative_to(base.resolve()/alias) else None
 except OSError:return None


def execution_holds(journal):
 con=sqlite3.connect(journal.as_uri()+'?mode=ro',uri=True,timeout=1)
 try:
  con.execute('PRAGMA query_only=ON')
  count=con.execute("SELECT count(*) FROM allocations WHERE phase IN ('dispatching','reconciled_hold','external_reduction')").fetchone()[0]
  count+=con.execute("SELECT count(*) FROM pending_allocations WHERE phase IN ('dispatching','replacing','held')").fetchone()[0]
  sdk=con.execute("SELECT count(*) FROM real_sdk_state WHERE held<>0").fetchone()[0] if con.execute("SELECT 1 FROM sqlite_master WHERE name='real_sdk_state'").fetchone() else 0
  return count+max(sdk,int(os.path.lexists(str(journal)+'.real-sdk-hold')))
 finally:con.close()

def signed_execution_grant(directory,config,now=None):
 try:
  now=time.time() if now is None else now
  if config.get('role')!='client' or config.get('enabled') is not True or config.get('execution_approved') is not True:return False
  for path in [directory,directory/'mt5-session-authorization',directory/'mt5-session-verifier-key.cred']:
   meta=path.lstat()
   if path.is_symlink() or meta.st_uid!=0 or meta.st_mode&0o077:return False
  frame=json.loads((directory/'mt5-session-authorization').read_bytes());message=frame['message']
  if message.get('protocol') not in ('ea-mt5-session-v1','ea-mt5-demo-session-v1') or (message.get('protocol')=='ea-mt5-demo-session-v1' and config['account_mode']!='demo'):return False
  if message['scope']!='connect-execute-'+config['account_mode'] or not 0<message['expires_ms']-message['issued_ms']<=3600000 or not message['issued_ms']<=now*1000<message['expires_ms']:return False
  key=subprocess.run(['systemd-creds','decrypt','--name=mt5-session-verifier-key',str(directory/'mt5-session-verifier-key.cred'),'-'],capture_output=True,check=True,timeout=3).stdout.decode().strip()
  canonical=json.dumps(message,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
  return hmac.compare_digest(frame['mac'],hmac.new(bytes.fromhex(key),b'request\0'+canonical,hashlib.sha256).hexdigest())
 except Exception:return False

def assess(report):
 alerts=[unit+': service unavailable' for unit,state in report['services'].items() if state!='active']
 alerts += ['Infrastructure upgrade/admission hold: '+reason for reason in report.get('resource_capacity',{}).get('reasons',[])]
 alerts += [a['alias']+': revoked execution worker remains active' for a in report.get('engine_enrollments',[]) if a.get('state')=='owner_suspended' and a.get('service_state')=='active']
 alerts += [a['alias']+': engine journal requires reconciliation' for a in report.get('engine_enrollments',[]) if isinstance(a.get('journal_holds'),int) and a['journal_holds']>0]
 alerts += [a['alias']+': execution journal unavailable' for a in report.get('engine_enrollments',[]) if a.get('state')=='owned_session' and a.get('journal_holds') is None]
 alerts += [a['alias']+': broker submission requires reconciliation' for a in report['accounts'] if isinstance(a.get('journal_holds'),int) and a['journal_holds']>0]
 # An idle production platform needs no trading grant. Each active financial
 # worker does: one tenant's valid grant must never cover another worker.
 alerts += [a['alias']+': active execution worker has no verified grant' for a in report.get('engine_enrollments',[]) if a.get('state')=='owned_session' and a.get('service_state')=='active' and a.get('grant_verified') is not True]
 if report.get("publisher",{}).get("installed") and not report["publisher"].get("metadata_fresh"):alerts.append("Root stop publisher metadata unavailable or stale")
 return alerts

def inventory():
 root=Path('/etc/ea-cloud');accounts=[]
 for file in sorted((root/'accounts').glob('*/account.json')):
  try:
   c=json.loads(file.read_text());alias=file.parent.name
   path=str(c.get('journal_path','')).replace('\\','/')
   if path.lower().startswith('z:'):path=path[2:]
   journal=owned_journal(path,alias);holds=None
   if journal is not None:
    db=sqlite3.connect(journal.as_uri()+'?mode=ro',uri=True,timeout=1)
    try:
     db.execute('PRAGMA query_only=ON');db.execute('PRAGMA busy_timeout=1000')
     holds=db.execute("SELECT count(*) FROM allocations WHERE phase IN ('dispatching','reconciled_hold','external_reduction')").fetchone()[0]
    finally:db.close()
   accounts.append({'alias':alias,'broker':c.get('broker'),'role':c.get('role'),'account_mode':c.get('account_mode'),'enabled':c.get('enabled') is True,'execution_approved':c.get('execution_approved') is True,'journal_holds':holds,'journal_inspected':holds is not None})
  except Exception:accounts.append({'alias':file.parent.name,'status':'inspection_unavailable'})
 units=['ea-engine-gateway','ea-readonly-account-relay','ea-private-provisioner','ea-bot-session-controller','ea-bot-stop-controller','ea-scanner-session-controller','ea-execution-gates','ssh','fail2ban']
 services={u:subprocess.run(['systemctl','is-active',u],capture_output=True,text=True,timeout=3).stdout.strip() for u in units}
 enrollment=[];engine_grant_active=False
 state=Path('/var/lib/ea-cloud/engine-enrollment/enrollments.sqlite3')
 if state.is_file():
  db=sqlite3.connect(state.as_uri()+'?mode=ro',uri=True,timeout=1)
  try:
   db.execute('PRAGMA query_only=ON')
   for alias,status,owner in db.execute('SELECT alias,state,owner_id FROM accounts ORDER BY alias'):
    if not re.fullmatch('[a-z][a-z0-9-]{0,47}',alias):continue
    prefix='ea-engine-standby@' if status in ('awaiting_owner','owned_standby') else 'ea-engine-worker@'
    unit=prefix+alias;active=subprocess.run(['systemctl','is-active',unit],capture_output=True,text=True,timeout=3).stdout.strip()
    holds=None;grant_verified=False
    try:
     host=json.loads((Path('/etc/ea-cloud/engine-accounts')/alias/'host.json').read_text());home=Path(host['home'])
     if home.parent not in (Path('/var/lib/ea-cloud/accounts'),Path('/var/lib/ea-cloud/selfservice-accounts')) or home.name!=alias or home!=home.resolve():raise ValueError()
     journal=owned_journal(home/'engine-state.sqlite3',alias,home.parent)
     if journal is not None:
      holds=execution_holds(journal)
     if status=='owned_session' and owner is not None and active=='active':
      directory=Path('/etc/ea-cloud/engine-accounts')/alias;grant_verified=signed_execution_grant(directory,json.loads((directory/'account.json').read_text()));engine_grant_active=engine_grant_active or grant_verified
    except Exception:holds=None
    enrollment.append(dict(alias=alias,state=status,owner_bound=owner is not None,unit=unit,service_state=active,journal_holds=holds,grant_verified=grant_verified))
    if status in ('awaiting_owner','owned_standby','owned_session'):services[unit]=active
  finally:db.close()
 publisher={'installed':subprocess.run(['systemctl','show','ea-execution-gates.service','--property=LoadState','--value'],capture_output=True,text=True,timeout=3).stdout.strip()=='loaded','metadata_fresh':False}
 if publisher['installed']:
  services['ea-execution-gates']=subprocess.run(['systemctl','is-active','ea-execution-gates'],capture_output=True,text=True,timeout=3).stdout.strip()
  try:
   file=Path('/run/ea-cloud-execution-gate/state.json');meta=file.stat();parent=file.parent.stat();data=json.loads(file.read_text());observed=data['observed_at'];expiry=data['expires_at'];now=time.time()
   publisher['metadata_fresh']=not file.is_symlink() and not file.parent.is_symlink() and meta.st_uid==parent.st_uid==0 and not (meta.st_mode|parent.st_mode)&0o022 and type(observed) in (int,float) and type(expiry) in (int,float) and 0<=now-observed<=3 and now<expiry<=observed+3 and type(data.get('stops_active')) is bool
  except Exception:pass

 return {'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'read_only':True,'engine_enrollments':enrollment,'accounts':accounts,'services':services,'publisher':publisher,'both_emergency_stops_active':all((root/'acceptance'/n).is_file() for n in ['XAUUSD.STOP','XAUUSD.CLEANUP_STOP']),'active_execution_grant':engine_grant_active,'production_api_env_available':(root/'api.env').is_file(),'process_database_url_bound':bool(os.environ.get('DATABASE_URL')),'process_encryption_secret_bound':bool(os.environ.get('SESSION_SECRET')),'external_alert_destination_config_available':(root/'alerts.env').is_file() or (root/'email-alerts.env').is_file(),'offsite_destination_config_available':(root/'offsite.env').is_file(),'broker_execution_or_production_readiness_claimed':False}
def provisioning_capacity(resource,config):
 images={v['image'] for v in config.get('dynamic_images',{}).values()}
 if not images:raise ValueError('Pinned broker images required')
 minimum=min(sum(p.stat().st_size for p in Path(image).rglob('*') if p.is_file()) for image in images)
 growth=max(2*1024**3,int(config.get('wine_bootstrap_growth_bytes',2*1024**3)))
 return resource.snapshot('/var/lib/ea-cloud',minimum,config,growth_bytes=growth)

if __name__=='__main__':
 if os.geteuid()!=0:raise SystemExit('Root required for private metadata inspection')
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path);args=parser.parse_args()
 report=inventory()
 try:
  import importlib.util
  resource_path=Path(__file__).with_name('resource-admission.py')
  if not resource_path.is_file():resource_path=Path(__file__).parent.parent/'provisioning/resource-admission.py'
  spec=importlib.util.spec_from_file_location('ea_resource_monitor',resource_path)
  resource=importlib.util.module_from_spec(spec);spec.loader.exec_module(resource)
  config=json.loads(Path('/etc/ea-cloud/private-provisioner/worker-driver.json').read_text())
  report['resource_capacity']=provisioning_capacity(resource,config)
 except Exception:
  report['resource_capacity']={'admit_new_account':False,'reasons':['RESOURCE_MEASUREMENT_UNAVAILABLE']}
 report['alerts']=assess(report)
 if args.output:
  # Fixed destination; no user-selected path or credential file replacement.
  if args.output!=Path('/var/lib/ea-cloud/monitor/engine-status.json'):raise SystemExit('Unsupported inventory destination')
  fd,tmp=tempfile.mkstemp(dir=args.output.parent)
  try:
   with os.fdopen(fd,'w') as f:json.dump(report,f);f.flush();os.fsync(f.fileno())
   os.chmod(tmp,0o644);os.replace(tmp,args.output)
  finally:
   if os.path.exists(tmp):os.unlink(tmp)
 print(json.dumps(report,indent=2));raise SystemExit(1 if report['alerts'] else 0)
