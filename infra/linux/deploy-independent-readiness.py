#!/usr/bin/env python3
"""Install an independently supervised readiness checker without restarting SDKs.
Run only from a reviewed checkout after its API build has passed.
"""
import os,json,shutil,subprocess,time,argparse
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('--release',type=Path,required=True);parser.add_argument('--base',type=Path,required=True);args=parser.parse_args()
src=Path(__file__).resolve().parents[2];release=args.release;base=args.base
assert os.geteuid()==0 and release.parent==Path('/opt/ea-cloud/releases') and base.parent==release.parent and base.is_dir()
assert not release.exists() and shutil.disk_usage('/').free>512*1024**2
run=lambda args:subprocess.run(args,check=True,capture_output=True,text=True,timeout=45)
pid=lambda unit:run(['systemctl','show',unit,'-p','MainPID','--value']).stdout.strip()
running=run(['systemctl','list-units','ea-engine-worker@*.service','--state=running','--no-legend','--plain']).stdout.splitlines()
before={u:pid(u) for u in ['ea-copy-engine',*[line.split()[0] for line in running]]}
shutil.copytree(base,release,ignore=shutil.ignore_patterns('__pycache__'))
for folder in ['infra/provisioning','vps-mt5-service']:
 shutil.copytree(src/folder,release/folder,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','.venv'))
shutil.copy2(src/'infra/linux/copy-session-authority.py',release/'infra/linux/copy-session-authority.py')
shutil.copytree(src/'artifacts/api-server/dist',release/'artifacts/api-server/dist',dirs_exist_ok=True)
units={'ea-bot-session-controller':'--serve','ea-bot-stop-controller':'--stop-only --serve','ea-scanner-session-controller':'--scanner-only --serve'}
paths={};record={'release':str(release),'old':{},'worker_pids_before':before,'financial_orders':0}
for unit,flags in units.items():
 path=Path('/etc/systemd/system')/(unit+'.service.d')/'zzzzzzzzzzzzzzzzzzzzzzzzzz-start-reuse.conf';record['old'][str(path)]=path.read_text();paths[unit]=path
checkpoint=Path('/var/lib/ea-cloud/validation')/('READINESS_DEPLOY_'+str(time.time_ns())+'.json');checkpoint.write_text(json.dumps(record,indent=2));checkpoint.chmod(0o600)
checker=Path('/etc/systemd/system/ea-bot-readiness-controller.service');assert not checker.exists()
try:
 run(['systemctl','stop','ea-bot-session-controller.timer'])
 run(['systemctl','stop',*units])
 for unit,flags in units.items():
  paths[unit].write_text('[Service]\nEnvironment=EA_COPY_LIVE_PERMIT=1\n'+('Environment=EA_BOT_READINESS_EXTERNAL=1\n' if unit=='ea-bot-session-controller' else '')+'ExecStart=\nExecStart=/opt/ea-cloud/infra/linux/.venv/bin/python '+str(release/'infra/provisioning/bot-session-controller.py')+' --helper '+str(release/'artifacts/api-server/dist/lib/bot-session-host-stream.mjs')+' '+flags+'\n')
 checker.write_text((src/'infra/linux/ea-bot-readiness-controller.service').read_text().replace('@RELEASE@',str(release)))
 run(['systemctl','daemon-reload']);run(['systemctl','enable','--now','ea-bot-readiness-controller.service']);run(['systemctl','start',*units]);run(['systemctl','start','ea-bot-session-controller.timer'])
 deadline=time.monotonic()+45
 while time.monotonic()<deadline:
  try:
   fresh=json.loads(Path('/var/lib/ea-cloud/validation/bot-readiness-last-cycle.json').read_text())
   if fresh['ready']>=1 and time.time()-fresh['observed_at']<3:break
  except (OSError,ValueError):pass
  time.sleep(1)
 for unit in [*units,'ea-bot-readiness-controller']:assert run(['systemctl','is-active',unit]).stdout.strip()=='active'
 after={u:pid(u) for u in before};assert before==after
 evidence=json.loads(Path('/var/lib/ea-cloud/validation/bot-readiness-last-cycle.json').read_text());assert evidence['ready']>=1 and time.time()-evidence['observed_at']<15
 record.update(completed=True,worker_pids_after=after,readiness=evidence);checkpoint.write_text(json.dumps(record,indent=2));print(json.dumps(record|{'old':'saved_privately'}))
except Exception:
 for p,text in record['old'].items():Path(p).write_text(text)
 run(['systemctl','disable','--now','ea-bot-readiness-controller.service']);checker.unlink(missing_ok=True);run(['systemctl','daemon-reload']);run(['systemctl','start',*units]);run(['systemctl','start','ea-bot-session-controller.timer']);raise
