#!/usr/bin/env python3
"""Deploy bounded live permits and activation reuse without restarting MT5 workers.
Run from a reviewed, built checkout. Reversible unit overrides are recorded privately.
"""
import argparse,importlib.util,json,os,shutil,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
PYTHON='/opt/ea-cloud/infra/linux/.venv/bin/python'
UNITS={'ea-bot-session-controller':'--serve','ea-bot-stop-controller':'--stop-only --serve','ea-scanner-session-controller':'--scanner-only --serve'}
OVERRIDE='zzzzzzzzzzzzzzzzzzzzzzzzzz-start-reuse.conf'
def run(args,**kw):return subprocess.run(args,check=True,capture_output=True,text=True,**kw)
def pid(unit):return run(['systemctl','show',unit,'-p','MainPID','--value']).stdout.strip()
def main():
 p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);p.add_argument('--release',type=Path,required=True);p.add_argument('--apply',action='store_true');a=p.parse_args()
 if os.geteuid()!=0 or a.release.exists() or a.release.parent!=Path('/opt/ea-cloud/releases') or a.base.parent!=a.release.parent or not a.base.is_dir():raise ValueError('New private release and existing rollback base required')
 if shutil.disk_usage('/').free<512*1024**2:raise ValueError('Insufficient release disk headroom')
 for name in ['bot-session-host.mjs','bot-session-host-stream.mjs','standalone-copy-engine.mjs']:
  if not (ROOT/'artifacts/api-server/dist/lib'/name).is_file():raise ValueError('Build reviewed checkout first')
 targets=[Path('/etc/systemd/system')/(u+'.service.d')/OVERRIDE for u in UNITS]+[Path('/etc/systemd/system/ea-copy-engine.service.d/99-live-permit.conf')]
 if any(p.exists() for p in targets):raise ValueError('Deployment override already exists; preserve it')
 if not a.apply:print(json.dumps(dict(preflight=True,release=str(a.release),orders_submitted=0)));return
 shutil.copytree(a.base,a.release,ignore=shutil.ignore_patterns('__pycache__'))
 for folder in ['infra/provisioning','vps-mt5-service']:
  shutil.copytree(ROOT/folder,a.release/folder,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','.venv'))
 shutil.copy2(ROOT/'infra/linux/copy-session-authority.py',a.release/'infra/linux/copy-session-authority.py')
 shutil.copytree(ROOT/'artifacts/api-server/dist',a.release/'artifacts/api-server/dist',dirs_exist_ok=True)
 workers=run(['systemctl','list-units','ea-engine-worker@*.service','--state=running','--no-legend','--plain']).stdout.splitlines()
 before={line.split()[0]:pid(line.split()[0]) for line in workers}
 record=Path('/var/lib/ea-cloud/validation')/('START_REUSE_DEPLOY_'+str(int(time.time()))+'.json')
 evidence=dict(release=str(a.release),rollback_base=str(a.base),overrides=[str(t) for t in targets],worker_pids_before=before,orders_submitted=0)
 record.write_text(json.dumps(evidence,indent=2));record.chmod(0o600)
 stopped=[];timers=[]
 try:
  for unit in UNITS:
   for timer in run(['systemctl','show',unit,'-p','TriggeredBy','--value']).stdout.split():
    if timer.endswith('.timer') and subprocess.run(['systemctl','is-active','--quiet',timer]).returncode==0:
     run(['systemctl','stop',timer]);timers.append(timer)
  for unit in UNITS:run(['systemctl','stop',unit]);stopped.append(unit)
  run(['systemctl','stop','ea-copy-engine'],timeout=85)
  if run(['systemctl','show','ea-copy-engine','-p','Result','--value']).stdout.strip()!='success':raise ValueError('Copier did not drain cleanly')
  # Mirror exactly the existing valid permit; this deployment cannot grant or
  # extend authority. Root controller remains the only bounded lease issuer.
  permit=json.loads(Path('/etc/ea-cloud/copy-engine/authorization.json').read_text())
  if permit.get('protocol')!='ea-copy-session-v1' or permit.get('confirmed') is not True or not time.time()<permit['expires_at'] or not permit['accounts']:raise ValueError('Existing active bounded permit required')
  spec=importlib.util.spec_from_file_location('deployed_permit',a.release/'infra/linux/copy-session-authority.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.publish_live_permit(permit)
  for unit,args in UNITS.items():
   target=Path('/etc/systemd/system')/(unit+'.service.d')/OVERRIDE;target.parent.mkdir(exist_ok=True)
   target.write_text('[Service]\nEnvironment=EA_COPY_LIVE_PERMIT=1\nExecStart=\nExecStart='+PYTHON+' '+str(a.release/'infra/provisioning/bot-session-controller.py')+' --helper '+str(a.release/'artifacts/api-server/dist/lib/bot-session-host-stream.mjs')+' '+args+'\n')
  targets[-1].write_text('[Service]\nRuntimeMaxSec=infinity\nExecStart=\nExecStart=/usr/bin/node '+str(a.release/'artifacts/api-server/dist/lib/standalone-copy-engine.mjs')+'\n')
  run(['systemctl','daemon-reload']);run(['systemctl','start','ea-copy-engine'],timeout=55)
  for unit in UNITS:run(['systemctl','start',unit])
  time.sleep(2)
  run(['systemctl','is-active','--quiet','ea-copy-engine'])
  for timer in timers:run(['systemctl','start',timer])
  after={unit:pid(unit) for unit in before}
  if before!=after:raise ValueError('Native SDK worker PID changed unexpectedly')
  evidence.update(worker_pids_after=after,completed=True,observed_at=time.time());record.write_text(json.dumps(evidence,indent=2));print(json.dumps(evidence))
 except Exception:
  for target in targets:target.unlink(missing_ok=True)
  run(['systemctl','daemon-reload'])
  run(['systemctl','start','ea-copy-engine'],timeout=55)
  for unit in stopped:run(['systemctl','start',unit])
  for timer in timers:run(['systemctl','start',timer])
  raise
if __name__=='__main__':main()
