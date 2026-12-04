#!/usr/bin/env python3
"""Stage reviewed workflow code and repin services with every financial gate closed."""
import argparse,json,os,shutil,subprocess,time
from pathlib import Path

def run(*args):return subprocess.run(args,check=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=120).stdout

def main():
 p=argparse.ArgumentParser();p.add_argument('--checkout',type=Path,required=True);p.add_argument('--release',required=True);a=p.parse_args()
 if os.geteuid()!=0 or not __import__('re').fullmatch(r'production-workflows-[a-z0-9-]+',a.release):raise ValueError('Reviewed root release required')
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
 targets=[]
 def override(unit,name,content):
  folder=Path('/etc/systemd/system')/(unit+'.service.d');folder.mkdir(exist_ok=True);path=folder/name
  if path.exists():raise ValueError('Existing deployment override must not be overwritten')
  path.write_text('[Service]\n'+content);targets.append(str(path))
 venv='/opt/ea-cloud/infra/linux/.venv/bin/'
 override('ea-engine-gateway','zzzzzz-production-workflows.conf','WorkingDirectory='+str(release/'vps-mt5-service')+'\nExecStartPre=\nExecStartPre=+'+venv+'python '+str(release/'infra/provisioning/engine-enrollment.py')+' --publish-runtime-only\n')
 for unit,mode in [('ea-bot-session-controller',''),('ea-bot-stop-controller',' --stop-only')]:
  override(unit,'zzzzzzzzzzz-production-workflows.conf','Type=simple\nEnvironment=EA_BOT_EXECUTION_ENABLED=0\nEnvironment=EA_BOT_LIVE_EXECUTION_ENABLED=0\nEnvironment=EA_BOT_AUTHORIZATION_MODE=authenticated\nEnvironment=EA_AUTOMATIC_LICENSE_ROUTING=1\nEnvironment=EA_SCANNER_EXECUTION_QUEUE=1\nExecStart=\nExecStart='+venv+'python '+str(release/'infra/provisioning/bot-session-controller.py')+' --helper '+str(release/'artifacts/api-server/dist/lib/bot-session-host-stream.mjs')+mode+' --serve\nRestart=on-failure\nRestartSec=3\n')
 override('ea-engine-worker@','zzzzzzzzzzz-production-workflows.conf','ExecStart=\nExecStart='+venv+'python '+str(release/'infra/linux/engine-supervisor.py')+'\n')
 override('ea-copy-engine','90-production-workflows.conf','Environment=EA_AUTOMATIC_LICENSE_ROUTING=1\nExecStart=\nExecStart=/usr/bin/node '+str(release/'artifacts/api-server/dist/lib/standalone-copy-engine.mjs')+'\n')
 scanner=Path('/etc/systemd/system/ea-scanner-session-controller.service')
 if scanner.exists():raise ValueError('Existing scanner service must be reviewed rather than overwritten')
 scanner.write_text((release/'infra/linux/ea-scanner-session-controller.service').read_text().replace('REPLACE_RELEASE',a.release));targets.append(str(scanner))
 (release/'DEPLOYMENT_OVERRIDES.json').write_text(json.dumps(targets,indent=2)+'\n')
 run('systemctl','daemon-reload')
 run('systemctl','restart','ea-engine-gateway','ea-bot-session-controller','ea-bot-stop-controller')
 run('systemctl','enable','--now','ea-scanner-session-controller')
 states={u:run('systemctl','is-active',u).strip() for u in ['ea-engine-gateway','ea-bot-session-controller','ea-bot-stop-controller','ea-scanner-session-controller']}
 print(json.dumps(dict(release=str(release),services=states,financial_execution_enabled=False,orders_submitted=0)))
if __name__=='__main__':main()
