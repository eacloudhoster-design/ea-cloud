#!/usr/bin/env python3
"""Pin single-form read-only onboarding. Never starts terminals, SDK execution or copying."""
import hashlib,json,os,subprocess
from pathlib import Path

def main():
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--release',required=True,type=Path);a=p.parse_args();r=a.release.resolve()
 if os.geteuid()!=0 or not str(r).startswith('/opt/ea-cloud/releases/bot-controller-'):raise ValueError('Reviewed root release required')
 if subprocess.check_output(['systemctl','list-units','ea-engine-worker@*.service','--state=active','--no-legend']).strip():raise ValueError('No execution window permitted during upgrade')
 if not all((Path('/etc/ea-cloud/acceptance')/n).is_file() for n in ['XAUUSD.STOP','XAUUSD.CLEANUP_STOP']):raise ValueError('Stops required')
 for p in ['infra/provisioning/dedicated-worker-driver.py','infra/provisioning/private-service.cjs','infra/linux/wine-readonly-api.py','vps-mt5-service/demo_readonly_probe.py']:
  f=r/p
  if not f.is_file() or f.is_symlink() or f.stat().st_uid!=0 or f.stat().st_mode&0o022:raise ValueError('Protected release required')
 subprocess.run(['systemctl','stop','ea-provisioning-intent-consumer.timer','ea-provisioning-intent-consumer.service'],check=True)
 cfgpath=Path('/etc/ea-cloud/private-provisioner/config.json');cfg=json.loads(cfgpath.read_text());old=cfg['driver'];driver=r/'infra/provisioning/dedicated-worker-driver.py';driver.chmod(0o555)
 cfg['driver']={'path':str(driver),'sha256':hashlib.sha256(driver.read_bytes()).hexdigest()}
 temp=cfgpath.with_suffix('.master-onboarding');fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'w') as f:json.dump(cfg,f);f.flush();os.fsync(f.fileno())
 os.replace(temp,cfgpath)
 drop=Path('/etc/systemd/system/ea-private-provisioner.service.d');drop.mkdir(exist_ok=True)
 (drop/'40-master-onboarding.conf').write_text('[Service]\nExecStart=\nExecStart=/usr/bin/node '+str(r/'infra/provisioning/private-service.cjs')+'\n')
 unit=Path('/etc/systemd/system/ea-selfservice-readonly@.service');text=unit.read_text();text='\n'.join('ExecStart=/usr/bin/python3 '+str(r/'infra/linux/wine-readonly-api.py') if line.startswith('ExecStart=') else line for line in text.splitlines())+'\n';unit.write_text(text)
 subprocess.run(['systemctl','daemon-reload'],check=True);subprocess.run(['systemctl','restart','ea-private-provisioner'],check=True);subprocess.run(['systemctl','enable','--now','ea-provisioning-intent-consumer.timer'],check=True)
 print(json.dumps({'release':str(r),'previous_driver':old,'execution_enabled':False,'terminal_restarted':False,'orders_submitted':0}))
if __name__=='__main__':main()
