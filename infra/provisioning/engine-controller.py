#!/opt/ea-cloud/infra/linux/.venv/bin/python
"""Explicit owner-controlled SDK handover. Never clears stops or sends orders."""
import argparse,importlib.util,json,os,re,subprocess,sys,time,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'vps-mt5-service'))
from demo_worker import DemoAccount,emergency_stop_active
from session_authority import private_file
REGISTRY=Path('/etc/ea-cloud/engine-router/registry.json')
spec=importlib.util.spec_from_file_location('enrollment',Path(__file__).with_name('engine-enrollment.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def owned_assignment(records,config,owner_kind,owner_id):
 return any((r['login'],r['server'],r['owner_kind'],r['owner_id'],r['role'])==(config.login,config.server,owner_kind,owner_id,config.role) and r.get('broker') in (None,config.broker) and r.get('mode') in (None,config.account_mode) for r in records)

def forwarded_ownership(value,owner_kind,owner_id,now=None):
 now=time.time() if now is None else now
 observed=value.get('observed_at')
 if value.get('protocol')!='ea-fresh-start-owner-v1' or value.get('owner_kind')!=owner_kind or value.get('owner_id')!=owner_id or type(observed) not in (int,float) or not now-5<=observed<=now+1 or not isinstance(value.get('owned'),list):raise ValueError('FRESH_ORIGINAL_START_OWNER_REQUIRED')
 records=[]
 for account in value['owned']:
  login=account.get('login');server=account.get('server')
  if type(login) is not int or login<=0 or not isinstance(server,str) or not server:raise ValueError('ORIGINAL_START_ACCOUNT_REQUIRED')
  records.append(dict(login=login,server=server,owner_kind=owner_kind,owner_id=owner_id,role=owner_kind))
 return records

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['start','stop']);p.add_argument('--alias',required=True);p.add_argument('--owner-proof-stdin',action='store_true');p.add_argument('--scope',choices=['connect-read','connect-execute-demo','connect-execute-live'],default='connect-read');p.add_argument('--seconds',type=int,default=300);p.add_argument('--demo-daily-drawdown-waiver',action='store_true');p.add_argument('--confirm-user-controlled-execution',action='store_true');args=p.parse_args()
 if not 1<=args.seconds<=3600:raise ValueError('Session lifetime must be bounded')
 if os.geteuid()!=0 or not re.fullmatch('[a-z][a-z0-9-]{0,47}',args.alias):raise ValueError('Managed root identity required')
 e=m.Enrollments(lock_timeout=55)
 try:
  row=e.db.execute('SELECT * FROM accounts WHERE alias=?',[args.alias]).fetchone()
  if not row or row['owner_kind'] is None:raise ValueError('Original owner enrollment required')
  directory=e.root/args.alias;config=DemoAccount.model_validate_json(private_file(directory/'account.json'))
  if args.demo_daily_drawdown_waiver and (args.action!='start' or args.scope!='connect-execute-demo' or config.account_mode!='demo'):raise ValueError('Demo waiver requires demo execution Start')
  host=json.loads(private_file(directory/'host.json'));registry=REGISTRY;data=json.loads(registry.read_text());binding=next(b for b in data['accounts'] if b['alias']==args.alias)
  if args.action=='start':
   if emergency_stop_active():raise ValueError('Emergency stops remain active')
   if args.scope!='connect-read' and not args.confirm_user_controlled_execution:raise ValueError('Explicit user-controlled execution authorization required')
   active=subprocess.run(['systemctl','is-active','ea-engine-worker@'+args.alias+'.service'],capture_output=True,text=True,timeout=3)
   if active.returncode not in (3,4) or active.stdout.strip() not in ('inactive','failed','unknown'):raise ValueError('Stop the prior SDK session before issuing another grant')
   if args.owner_proof_stdin:
    raw=sys.stdin.buffer.read(1048577)
    if len(raw)>1048576:raise ValueError('PRIVATE_START_OWNER_FRAME_TOO_LARGE')
    records=forwarded_ownership(json.loads(raw),row['owner_kind'],row['owner_id'])
   else:
    proof=subprocess.run(['/usr/bin/node',str(Path(__file__).with_name('export-engine-bindings.cjs')),'--owned-identity',hashlib.sha256(json.dumps([config.login,config.server],separators=(',',':')).encode()).hexdigest()],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=120)
    records=json.loads(proof.stdout)
   if not owned_assignment(records,config,row['owner_kind'],row['owner_id']):raise ValueError('Fresh owner authorization unavailable')
   if args.scope!='connect-read':
    if config.role!='client' or args.scope!='connect-execute-'+config.account_mode:raise ValueError('Execution scope must match receiving account mode')
    if config.risk_policy is None or config.risk_policy.tenant_id!=row['owner_kind']+':'+str(row['owner_id']):raise ValueError('Original-owner approved risk policy required')
    config.enabled=True;config.execution_approved=True
   else:config.enabled=False;config.execution_approved=False
   m.atomic(directory/'account.json',config.model_dump())
   command=[sys.executable,str(ROOT/'vps-mt5-service/session_authority.py'),'--directory',str(directory),'--scope',args.scope,'--seconds',str(args.seconds)]
   if args.confirm_user_controlled_execution:command.append('--confirm-user-controlled-execution')
   if args.demo_daily_drawdown_waiver:command.append('--demo-daily-drawdown-waiver')
   subprocess.run(command,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   subprocess.run(['systemctl','stop','ea-engine-standby@'+args.alias+'.service',host['readonly_unit']],check=True)
   if args.scope!='connect-read':
    # Reader shutdown can retire a shared Wine desktop. Recreate only this
    # bound terminal after quiescing readers, before grant-checked permissions.
    terminal=subprocess.run(['systemctl','is-active',host['terminal_unit']],capture_output=True,text=True,timeout=3)
    if terminal.returncode!=0 or terminal.stdout.strip()!='active':subprocess.run(['systemctl','restart',host['terminal_unit']],check=True)
    from terminal_permission_authority import configure_in_service
    configure_in_service(directory,Path(host['home']))
   binding['standby']=False;binding['enrollment_state']='owned_session'
   with e.db:e.db.execute("UPDATE accounts SET state='owned_session',updated_at=? WHERE identity=?",[time.time(),row['identity']])
   m.atomic(registry,data);m.publish_runtime()
   subprocess.run(['systemctl','start','ea-engine-worker@'+args.alias+'.service'],check=True)
  else:
   had_execution=config.enabled or config.execution_approved
   subprocess.run(['systemctl','stop','ea-engine-worker@'+args.alias+'.service'],check=True)
   config.enabled=False;config.execution_approved=False;m.atomic(directory/'account.json',config.model_dump())
   binding['standby']=True;binding['enrollment_state']='owned_standby'
   with e.db:e.db.execute("UPDATE accounts SET state='owned_standby',updated_at=? WHERE identity=?",[time.time(),row['identity']])
   m.atomic(registry,data);m.publish_runtime()
   # Reload the already reviewed read-only terminal login configuration after
   # an execution handover; an owner may have enabled AutoTrading in that session.
   if had_execution:
    # A healthy terminal can revoke both algorithmic and external-Python
    # permissions without destroying its broker session. Failure retains the
    # reviewed cold read-only restart path; never acknowledge a UI guess.
    revoked=False
    try:
     from terminal_permission_authority import configure_in_service
     configure_in_service(directory,Path(host['home']),revoke_only=True)
     subprocess.run(['systemctl','start',host['readonly_unit']],check=True)
     spec=importlib.util.spec_from_file_location('stop_readonly_proof',Path(__file__).with_name('production-execution-policy.py'));policy=importlib.util.module_from_spec(spec);spec.loader.exec_module(policy)
     # Type=simple reports process creation before the local read-only HTTP
     # listener binds. Retry that readiness gap; never accept an unverified flag.
     import urllib.error
     until=time.monotonic()+12
     while True:
      try:
       proof=policy.cold_proof(args.alias,config);revoked=proof.get('automated_trading_enabled') is False;break
      except (urllib.error.URLError,TimeoutError):
       if time.monotonic()>=until:raise
       time.sleep(.15)
    except Exception as error:
     revoked=False
     try:
      target=directory/'stop-readonly-fallback.json';fd=os.open(target,os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_NOFOLLOW,0o600)
      with os.fdopen(fd,'w') as output:json.dump(dict(observed_at=time.time(),alias=args.alias,error_type=type(error).__name__,http_status=getattr(error,'code',None)),output)
     except OSError:pass # Stop must not depend on diagnostic disk availability.
    if not revoked:subprocess.run(['systemctl','restart',host['terminal_unit']],check=True)
   subprocess.run(['systemctl','start',host['readonly_unit'],'ea-engine-standby@'+args.alias+'.service'],check=True)
  with e.db:e.db.execute('INSERT INTO audit(identity,event,observed_at) VALUES(?,?,?)',[row['identity'],'operator_session_'+args.action,time.time()])
  print(json.dumps({'action':args.action,'alias':args.alias,'orders_submitted':0,'stops_modified':False,'journal_reset':False}))
 finally:e.close()
if __name__=='__main__':
 try:main()
 except Exception as error:
  import traceback
  evidence={'observed_at':time.time(),'error_type':type(error).__name__,'frames':[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(error.__traceback__)]}
  if isinstance(error,subprocess.CalledProcessError):evidence.update(returncode=error.returncode,command=Path(error.cmd[0]).name)
  try:
   path=Path('/var/lib/ea-cloud/validation/engine-controller-last-error.json')
   fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
   with os.fdopen(fd,'w') as stream:json.dump(evidence,stream)
  except OSError:pass
  raise SystemExit('ACCOUNT_CONTROLLER_HELD: verify original owner, policy, stops and exclusive handover') from None
