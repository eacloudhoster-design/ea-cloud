#!/usr/bin/env python3
"""Update only the pinned root driver; never restarts terminals or replays work."""
import hashlib,json,os,shutil,subprocess,time
from pathlib import Path

def main():
 if os.geteuid()!=0:raise ValueError('Root required')
 source=Path(__file__).resolve().parents[2];name='infra/provisioning/dedicated-worker-driver.py'
 commit=subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()
 blob=subprocess.check_output(['git','-C',str(source),'show',commit+':'+name])
 if blob!=(source/name).read_bytes():raise ValueError('Commit driver before deployment')
 release=Path('/opt/ea-cloud/releases')/('engine-driver-'+commit[:12]);release.mkdir(mode=0o755,exist_ok=True)
 target=release/'dedicated-worker-driver.py'
 if target.exists() and target.read_bytes()!=blob:raise ValueError('Immutable driver conflict')
 if not target.exists():target.write_bytes(blob);target.chmod(0o555)
 digest=hashlib.sha256(blob).hexdigest()
 manifest=release/'RELEASE_MANIFEST.json'
 if not manifest.exists():manifest.write_text(json.dumps(dict(commit=commit,path=name,sha256=digest),indent=2)+'\n');manifest.chmod(0o444)
 config=Path('/etc/ea-cloud/private-provisioner/config.json');prior=config.read_bytes();cfg=json.loads(prior)
 backup=Path('/var/backups/ea-cloud')/release.name;backup.mkdir(mode=0o700,exist_ok=True)
 saved=backup/'config.json'
 if not saved.exists():saved.write_bytes(prior);saved.chmod(0o600)
 cfg['driver']=dict(path=str(target),sha256=digest)
 temporary=config.with_name('.driver-update-'+str(os.getpid()))
 fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'w') as f:json.dump(cfg,f);f.write('\n');f.flush();os.fsync(f.fileno())
 os.replace(temporary,config)
 subprocess.run(['systemctl','restart','ea-private-provisioner'],check=True)
 subprocess.run(['systemctl','is-active','ea-private-provisioner'],check=True,stdout=subprocess.DEVNULL)
 print(json.dumps(dict(observed_at=time.time(),commit=commit,driver_release=str(release),sha256=digest,provisioner_active=True,terminal_restarted=False,financial_execution=False)))
if __name__=='__main__':main()
