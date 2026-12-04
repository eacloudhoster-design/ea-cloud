#!/usr/bin/env python3
"""Upgrade private API/ownership routing only. No frontend, terminal or financial activation."""
import hashlib,io,json,os,shutil,subprocess,tarfile
from pathlib import Path

def main():
 if os.geteuid()!=0:raise ValueError('Root required')
 if Path('/etc/ea-cloud/copy-engine/authorization.json').exists():raise ValueError('Existing copier permit requires a maintenance handover')
 source=Path(__file__).resolve().parents[2];commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip()
 manifest=json.loads(Path('/var/lib/ea-cloud/validation/engine-management-build-20261117-final/manifest.json').read_text())
 for name,digest in manifest['source_patches'].items():
  if hashlib.sha256((source/name).read_bytes()).hexdigest()!=digest:raise ValueError('Rebuild private candidate after source changes')
 bundle=Path(manifest['bundle'])
 if hashlib.sha256(bundle.read_bytes()).hexdigest()!=manifest['sha256']:raise ValueError('Private candidate integrity mismatch')
 release=Path('/opt/ea-cloud/releases')/('engine-api-'+commit[:12]);release.mkdir(mode=0o755)
 data=subprocess.check_output(['git','archive',commit,'infra/linux','infra/provisioning','vps-mt5-service'],cwd=source)
 with tarfile.open(fileobj=io.BytesIO(data)) as tar:tar.extractall(release,filter='data')
 api=release/'artifacts/api-server';api.mkdir(parents=True);shutil.copytree(bundle.parent,api/'dist')
 (api/'management-start.mjs').write_text("process.env.EA_MT5_MANAGEMENT_ONLY='1';await import('./dist/index.mjs');\n")
 (api/'node_modules').symlink_to('/opt/ea-cloud/artifacts/api-server/node_modules',target_is_directory=True)
 (release/'RELEASE_MANIFEST.json').write_text(json.dumps(dict(commit=commit,management_build=manifest),indent=2)+'\n')
 for p in release.rglob('*'):
  if not p.is_symlink():p.chmod(0o555 if p.is_dir() else 0o444)
 subprocess.run(['python3',str(release/'infra/linux/management-canary.py'),str(release)],check=True)
 overrides={
 'ea-engine-management.service':f'Environment=EA_RELEASE_COMMIT={commit}\nExecStart=\nExecStart=/usr/bin/node {release}/infra/linux/management-provisioning-launch.mjs\n',
 'ea-engine-gateway.service':f'WorkingDirectory={release}/vps-mt5-service\nExecStartPre=\nExecStartPre=+/opt/ea-cloud/infra/linux/.venv/bin/python {release}/infra/provisioning/engine-enrollment.py --publish-runtime-only\n',
 'ea-engine-enrollment.service':f'ExecStart=\nExecStart=/opt/ea-cloud/infra/linux/.venv/bin/python {release}/infra/provisioning/engine-enrollment.py --consume-owned-inventory\n',
 'ea-engine-inventory.service':f'ExecStart=\nExecStart=/opt/ea-cloud/infra/linux/.venv/bin/python {release}/infra/linux/engine-inventory.py --output /var/lib/ea-cloud/monitor/engine-status.json\n'}
 backup=Path('/var/backups/ea-cloud')/release.name;backup.mkdir(mode=0o700)
 for unit,text in overrides.items():
  directory=Path('/etc/systemd/system')/(unit+'.d');directory.mkdir(exist_ok=True);target=directory/'98-private-api-release.conf'
  if target.exists():shutil.copy2(target,backup/(unit+'.override'))
  target.write_text('[Service]\n'+text);target.chmod(0o644)
 subprocess.run(['systemctl','stop','ea-engine-enrollment.timer'],check=True)
 try:
  subprocess.run(['systemctl','daemon-reload'],check=True)
  subprocess.run(['systemctl','restart','ea-engine-gateway','ea-engine-management'],check=True)
  subprocess.run(['systemctl','start','ea-engine-enrollment','ea-engine-inventory'],check=True)
 finally:subprocess.run(['systemctl','start','ea-engine-enrollment.timer'],check=True)
 print(json.dumps(dict(commit=commit,api_release=str(release),rollback_directory=str(backup),financial_execution_enabled=False,terminals_restarted=False,frontend_changed=False,remote_hosting_changed=False)))
if __name__=='__main__':main()
