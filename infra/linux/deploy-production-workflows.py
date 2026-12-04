#!/usr/bin/env python3
"""Stage reviewed workflow code and repin services with every financial gate closed."""
import argparse,json,os,shutil,subprocess,time
from pathlib import Path

def run(*args):return subprocess.run(args,check=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=120).stdout

def main():
 p=argparse.ArgumentParser();p.add_argument('--checkout',type=Path,required=True);p.add_argument('--release',required=True);p.add_argument('--upgrade-from');a=p.parse_args()
 if os.geteuid()!=0 or not __import__('re').fullmatch(r'production-workflows-[a-z0-9-]+',a.release):raise ValueError('Reviewed root release required')
 previous=Path('/opt/ea-cloud/releases')/a.upgrade_from if a.upgrade_from else None
 if previous is not None and (not __import__('re').fullmatch(r'production-workflows-[a-z0-9-]+',a.upgrade_from) or not (previous/'DEPLOYMENT.json').is_file()):raise ValueError('Known prior production release required')
 source=a.checkout.resolve();release=Path('/opt/ea-cloud/releases')/a.release
 if release.exists():raise ValueError('Immutable release already exists')
 if not all((Path('/etc/ea-cloud/acceptance')/n).is_file() for n in ('XAUUSD.STOP','XAUUSD.CLEANUP_STOP')):raise ValueError('Both financial stop latches must remain asserted')
 active=run('systemctl','list-units','--type=service','--state=active','--no-legend','ea-engine-worker@*','ea-copy-engine.service')
 if active.strip():raise ValueError('Execution must already be stopped')
 if not (source/'artifacts/api-server/dist/lib/bot-session-host-stream.mjs').is_file():raise ValueError('Reviewed build required')
 release.mkdir(mode=0o755)
 for name in ['vps-mt5-service','infra/provisioning','infra/linux','artifacts/api-server/dist']:
  shutil.copytree(source/name,release/name,ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.map','node_modules','.venv'))
 units=['ea-engine-gateway','ea-bot-session-controller','ea-bot-stop-controller','ea-copy-engine']
 evidence={'created_at':time.time(),'release':str(release),'tree':run('git','-C',str(source),'rev-parse','HEAD^{tree}').strip(),'previous':{unit:run('systemctl','show',unit,'-p','ExecStart','-p','WorkingDirectory','-p','DropInPaths') for unit in units},'orders_submitted':0,'financial_execution_enabled':False}
 (release/'DEPLOYMENT.json').write_text(json.dumps(evidence,indent=2)+'\n')
 targets=[];before={}
 def override(unit,name,content):
  folder=Path('/etc/systemd/system')/(unit+'.service.d');folder.mkdir(exist_ok=True);path=folder/name
  if path.exists():
   if previous is None or str(previous) not in path.read_text():raise ValueError('Unrecognized deployment override must not be overwritten')
   before[str(path)]=path.read_text()
  path.write_text('[Service]\n'+content);targets.append(str(path))
 venv='/opt/ea-cloud/infra/linux/.venv/bin/'
 override('ea-engine-gateway','zzzzzz-production-workflows.conf','WorkingDirectory='+str(release/'vps-mt5-service')+'\nExecStartPre=\nExecStartPre=+'+venv+'python '+str(release/'infra/provisioning/engine-enrollment.py')+' --publish-runtime-only\n')
 for unit,mode in [('ea-bot-session-controller',''),('ea-bot-stop-controller',' --stop-only')]:
  override(unit,'zzzzzzzzzzz-production-workflows.conf','Type=simple\nEnvironment=EA_BOT_EXECUTION_ENABLED=0\nEnvironment=EA_BOT_LIVE_EXECUTION_ENABLED=0\nEnvironment=EA_BOT_AUTHORIZATION_MODE=authenticated\nEnvironment=EA_AUTOMATIC_LICENSE_ROUTING=1\nEnvironment=EA_SCANNER_EXECUTION_QUEUE=1\nExecStart=\nExecStart='+venv+'python '+str(release/'infra/provisioning/bot-session-controller.py')+' --helper '+str(release/'artifacts/api-server/dist/lib/bot-session-host-stream.mjs')+mode+' --serve\nRestart=on-failure\nRestartSec=3\n')
 override('ea-engine-worker@','zzzzzzzzzzz-production-workflows.conf','ExecStart=\nExecStart='+venv+'python '+str(release/'infra/linux/engine-supervisor.py')+'\n')
 override('ea-engine-standby@','zzzzzzzzzzz-production-workflows.conf','ExecStart=\nExecStart='+venv+'python '+str(release/'infra/linux/engine-supervisor.py')+'\n')
 override('ea-copy-engine','90-production-workflows.conf','Environment=EA_AUTOMATIC_LICENSE_ROUTING=1\nExecStart=\nExecStart=/usr/bin/node '+str(release/'artifacts/api-server/dist/lib/standalone-copy-engine.mjs')+'\n')
 scanner=Path('/etc/systemd/system/ea-scanner-session-controller.service')
 if scanner.exists():
  if previous is None or str(previous) not in scanner.read_text():raise ValueError('Unrecognized scanner service must be reviewed')
  before[str(scanner)]=scanner.read_text()
 scanner.write_text((release/'infra/linux/ea-scanner-session-controller.service').read_text().replace('REPLACE_RELEASE',a.release));targets.append(str(scanner))
 (release/'DEPLOYMENT_OVERRIDES.json').write_text(json.dumps(targets,indent=2)+'\n')
 (release/'OVERRIDES_BEFORE.json').write_text(json.dumps(before,indent=2)+'\n')
 if previous is not None:
  for unit in ['ea-private-provisioner','ea-provisioning-intent-consumer']:
   path=Path('/etc/systemd/system')/(unit+'.service.d/zzzzzz-production-readonly.conf')
   if path.exists():
    text=path.read_text()
    if str(previous) not in text:raise ValueError('Unrecognized read-only deployment')
    before[str(path)]=text;path.write_text(text.replace(str(previous),str(release)));targets.append(str(path))
  config=Path('/etc/ea-cloud/private-provisioner/config.json');value=json.loads(config.read_text())
  if value['driver']['path']==str(previous/'infra/provisioning/dedicated-worker-driver.py'):
   fd=os.open(release/'READONLY_SERVICE_BEFORE.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
   with os.fdopen(fd,'w') as stream:json.dump(value,stream)
   entry=release/'infra/provisioning/dedicated-worker-driver.py';entry.chmod(0o755)
   value['driver']={'path':str(entry),'sha256':__import__('hashlib').sha256(entry.read_bytes()).hexdigest()}
   temporary=config.with_name('.production-upgrade-'+str(time.time_ns()));fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
   with os.fdopen(fd,'w') as stream:json.dump(value,stream);stream.flush();os.fsync(stream.fileno())
   os.replace(temporary,config)
  (release/'DEPLOYMENT_OVERRIDES.json').write_text(json.dumps(targets,indent=2)+'\n');(release/'OVERRIDES_BEFORE.json').write_text(json.dumps(before,indent=2)+'\n')
 run('systemctl','daemon-reload')
 run('systemctl','restart','ea-engine-gateway','ea-bot-session-controller','ea-bot-stop-controller')
 run('systemctl','enable','--now','ea-scanner-session-controller')
 run('systemctl','restart','ea-scanner-session-controller')
 if previous is not None:run('systemctl','restart','ea-private-provisioner')
 states={u:run('systemctl','is-active',u).strip() for u in ['ea-engine-gateway','ea-bot-session-controller','ea-bot-stop-controller','ea-scanner-session-controller']}
 print(json.dumps(dict(release=str(release),services=states,financial_execution_enabled=False,orders_submitted=0)))
if __name__=='__main__':main()
