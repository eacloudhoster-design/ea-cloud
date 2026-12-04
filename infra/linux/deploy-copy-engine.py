#!/usr/bin/env python3
"""Install the dormant queue worker and operator tools. No permit or service start."""
import io,hashlib,json,os,subprocess,tarfile,shutil
from pathlib import Path

def main():
 if os.geteuid()!=0:raise ValueError('Root required')
 source=Path(__file__).resolve().parents[2];commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip()
 candidate=Path('/var/lib/ea-cloud/validation/engine-copy-worker-20261117');manifest=json.loads((candidate/'manifest.json').read_text())
 if manifest['entry_sha256']!=hashlib.sha256((source/'artifacts/api-server/src/lib/standalone-copy-engine.ts').read_bytes()).hexdigest() or manifest['bundle_sha256']!=hashlib.sha256((candidate/'standalone-copy-engine.mjs').read_bytes()).hexdigest():raise ValueError('Validated copy artifact changed')
 release=Path('/opt/ea-cloud/releases')/('engine-copier-'+commit[:12]);release.mkdir(mode=0o755)
 data=subprocess.check_output(['git','archive',commit,'infra/linux','infra/provisioning','vps-mt5-service'],cwd=source)
 with tarfile.open(fileobj=io.BytesIO(data)) as tar:tar.extractall(release,filter='data')
 api=release/'artifacts/api-server/dist';api.mkdir(mode=0o755,parents=True);shutil.copy2(candidate/'standalone-copy-engine.mjs',api)
 (release/'RELEASE_MANIFEST.json').write_text(json.dumps(dict(commit=commit,copy_worker=manifest,service_started=False),indent=2)+'\n')
 for p in release.rglob('*'):p.chmod(0o555 if p.is_dir() else 0o444)
 unit=(source/'infra/linux/ea-copy-engine.service').read_text().replace('/opt/ea-engine/artifacts/api-server/dist/standalone-copy-engine.mjs',str(api/'standalone-copy-engine.mjs'))
 p=Path('/etc/systemd/system/ea-copy-engine.service')
 if p.exists():
  active=subprocess.check_output(['systemctl','show','ea-copy-engine','--property=ActiveState','--value'],text=True).strip()
  if active!='inactive' or Path('/etc/ea-cloud/copy-engine/authorization.json').exists():raise ValueError('Active or permitted copier requires explicit maintenance handover')
  backup=Path('/var/backups/ea-cloud')/release.name;backup.mkdir(mode=0o700,exist_ok=True);shutil.copy2(p,backup/'ea-copy-engine.service')
 p.write_text(unit);p.chmod(0o644)
 subprocess.run(['systemd-analyze','verify',str(p)],check=True,capture_output=True);subprocess.run(['systemctl','daemon-reload'],check=True)
 print(json.dumps(dict(commit=commit,copier_release=str(release),service_installed=True,service_started=False,authorization_issued=False,financial_orders=0)))
if __name__=='__main__':main()
