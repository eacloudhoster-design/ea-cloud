#!/usr/bin/env python3
"""Roll only SDK-denied standbys to committed execution code. Never starts SDK sessions."""
import io,json,os,subprocess,tarfile,time,urllib.request
from pathlib import Path

def main():
 if os.geteuid()!=0:raise ValueError('Root required')
 source=Path(__file__).resolve().parents[2];commit=subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()
 rows=json.loads(Path('/etc/ea-cloud/engine-router/registry.json').read_text())['accounts']
 for row in rows:
  if row.get('standby') is not True:raise ValueError('Active or retained owner session requires explicit maintenance handover')
  state=subprocess.run(['systemctl','is-active','ea-engine-worker@'+row['alias']],capture_output=True,text=True)
  if state.returncode not in (3,4) or state.stdout.strip() not in ('inactive','failed','unknown'):raise ValueError('SDK controller must not be interrupted')
 release=Path('/opt/ea-cloud/releases')/('engine-execution-'+commit[:12])
 if release.exists():raise ValueError('Immutable execution release already exists')
 release.mkdir(mode=0o755)
 data=subprocess.check_output(['git','-C',str(source),'archive',commit,'vps-mt5-service','infra/linux/engine-supervisor.py'])
 with tarfile.open(fileobj=io.BytesIO(data)) as tar:tar.extractall(release,filter='data')
 for p in release.rglob('*'):p.chmod(0o555 if p.is_dir() else 0o444)
 for kind in ('worker','standby'):
  directory=Path('/etc/systemd/system')/('ea-engine-'+kind+'@.service.d');directory.mkdir(mode=0o755,exist_ok=True)
  p=directory/'zz-execution-release.conf';p.write_text('[Service]\nExecStart=\nExecStart=/opt/ea-cloud/infra/linux/.venv/bin/python '+str(release/'infra/linux/engine-supervisor.py')+'\n');p.chmod(0o644)
 subprocess.run(['systemctl','daemon-reload'],check=True)
 verified=[]
 for row in rows:
  alias=row['alias'];subprocess.run(['systemctl','restart','ea-engine-standby@'+alias],check=True)
  token=subprocess.check_output(['systemd-creds','decrypt','--name=api-token',str(Path('/etc/ea-cloud/engine-accounts')/alias/'api-token.cred'),'-'],stderr=subprocess.DEVNULL).decode().strip()
  end=time.monotonic()+90
  while True:
   try:
    request=urllib.request.Request(row['url']+'/livez',headers={'Authorization':'Bearer '+token})
    with urllib.request.urlopen(request,timeout=3) as response:status=json.load(response)
    if status.get('process_alive') is True and status.get('operational_mode')=='standby' and status.get('sdk_dispatch_permitted') is False:break
   except Exception:pass
   if time.monotonic()>=end:raise ValueError('Standby failed authenticated readiness')
   time.sleep(.5)
  verified.append(alias)
 print(json.dumps(dict(commit=commit,execution_release=str(release),standbys_verified=verified,sdk_sessions_started=0,orders_submitted=0,terminals_restarted=False)))
if __name__=='__main__':main()
