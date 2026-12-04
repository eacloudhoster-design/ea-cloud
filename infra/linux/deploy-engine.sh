#!/bin/bash
# VPS only: immutable engine release, status relay, dormant execution router,
# stop publisher, non-executing standbys and local monitoring. No SDK execution grant.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo 'Root required'; exit 1; }
source_root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
release_commit=$(git -C "$source_root" rev-parse HEAD)
release_dir=/opt/ea-cloud/releases/engine-${release_commit:0:12}
backup_dir=/var/backups/ea-cloud/engine-${release_commit:0:12}
install -d -m 0700 "$backup_dir" /etc/ea-cloud/engine-router
getent group ea-engine-router >/dev/null || groupadd --system ea-engine-router
getent group ea-engine-api >/dev/null || groupadd --system ea-engine-api
install -d -m 0750 -o root -g ea-engine-api /run/ea-engine-assignments
install -d -m 0750 -o root -g ea-engine-router /run/ea-engine-routing
printf 'd /run/ea-engine-routing 0750 root ea-engine-router -\nd /run/ea-engine-assignments 0750 root ea-engine-api -\n' > /etc/tmpfiles.d/ea-engine-routing.conf
if [ ! -d "$release_dir" ]; then
 install -d -m 0755 "$release_dir"
 git -C "$source_root" archive "$release_commit" vps-mt5-service infra/linux infra/provisioning | tar -x -C "$release_dir"
 chmod -R a-w "$release_dir"
fi
export EA_ENGINE_RELEASE_DIR="$release_dir" EA_ENGINE_BACKUP_DIR="$backup_dir" EA_ENGINE_RELEASE_COMMIT="$release_commit" EA_ENGINE_SOURCE_ROOT="$source_root"
python3 - <<'PY'
import json,os,secrets,shutil
from pathlib import Path
release=Path(os.environ['EA_ENGINE_RELEASE_DIR']);backup=Path(os.environ['EA_ENGINE_BACKUP_DIR'])
units=Path('/etc/systemd/system')
manifest_path=Path('/var/lib/ea-cloud/validation/engine-management-build-20261117-final/manifest.json')
manifest=json.loads(manifest_path.read_text());source=Path(os.environ['EA_ENGINE_SOURCE_ROOT'])
import hashlib
for name,digest in manifest['source_patches'].items():
 if hashlib.sha256((source/name).read_bytes()).hexdigest()!=digest:raise ValueError('Management source changed after verified build')
bundle=Path(manifest['bundle'])
if hashlib.sha256(bundle.read_bytes()).hexdigest()!=manifest['sha256']:raise ValueError('Management artifact integrity mismatch')
api=release/'artifacts/api-server';api.mkdir(parents=True,exist_ok=True)
shutil.copytree(bundle.parent,api/'dist',dirs_exist_ok=True)
(api/'management-start.mjs').write_text("process.env.EA_MT5_MANAGEMENT_ONLY='1';await import('./dist/index.mjs');\n")
if not (api/'node_modules').exists():(api/'node_modules').symlink_to('/opt/ea-cloud/artifacts/api-server/node_modules',target_is_directory=True)
(release/'RELEASE_MANIFEST.json').write_text(json.dumps({'commit':os.environ['EA_ENGINE_RELEASE_COMMIT'],'management_build':manifest},indent=2)+'\n')
for name in ['ea-execution-gates.service','ea-engine-inventory.service','ea-engine-inventory.timer','ea-engine-alerts.service','ea-engine-alerts.timer','ea-engine-worker@.service','ea-account-identity@.service','ea-engine-standby@.service','ea-engine-enrollment.service','ea-engine-enrollment.timer','ea-engine-gateway.service']:
 target=units/name
 if target.exists() and not (backup/name).exists():shutil.copy2(target,backup/name)
 if name=='ea-engine-gateway.service':continue
 text=(release/'infra/linux'/name).read_text().replace('/opt/ea-cloud/infra/linux/publish-execution-gates.py',str(release/'infra/linux/publish-execution-gates.py')).replace('/opt/ea-cloud/infra/linux/engine-inventory.py',str(release/'infra/linux/engine-inventory.py')).replace('/opt/ea-cloud/infra/linux/engine-alerts.py',str(release/'infra/linux/engine-alerts.py')).replace('/opt/ea-engine/infra/linux/engine-supervisor.py',str(release/'infra/linux/engine-supervisor.py')).replace('/opt/ea-engine/infra/provisioning/engine-enrollment.py',str(release/'infra/provisioning/engine-enrollment.py')).replace('/opt/ea-engine/infra/provisioning/account-identity.py',str(release/'infra/provisioning/account-identity.py'))
 target.write_text(text);target.chmod(0o644)
root=Path('/etc/ea-cloud/engine-router')
for name,value in [('registry.json',json.dumps({'accounts':[]})),('router-token',secrets.token_hex(32))]:
 path=root/name
 if not path.exists():
  fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
  with os.fdopen(fd,'w') as stream:stream.write(value+'\n')
(unit:=units/'ea-engine-gateway.service').write_text(f'''[Unit]
Description=EA Cloud private signed-session account gateway
After=network-online.target
[Service]
DynamicUser=yes
SupplementaryGroups=ea-engine-router
Environment=EA_ENGINE_REGISTRY_FILE=/run/ea-engine-routing/registry.json
ReadWritePaths=/run/ea-engine-routing /run/ea-engine-assignments
ExecStartPre=+/opt/ea-cloud/infra/linux/.venv/bin/python {release}/infra/provisioning/engine-enrollment.py --publish-runtime-only
WorkingDirectory={release}/vps-mt5-service
LoadCredential=registry.json:/etc/ea-cloud/engine-router/registry.json
LoadCredential=router-token:/etc/ea-cloud/engine-router/router-token
ExecStart=/opt/ea-cloud/infra/linux/.venv/bin/uvicorn account_dispatch:from_environment --factory --host 127.0.0.1 --port 8004 --no-access-log --no-server-header --limit-concurrency 64 --timeout-keep-alive 5
Restart=on-failure
RestartSec=5
TimeoutStopSec=10
UMask=0077
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
IPAddressDeny=any
IPAddressAllow=localhost
MemoryHigh=128M
MemoryMax=192M
TasksMax=64
[Install]
WantedBy=multi-user.target
''');unit.chmod(0o644)
override=units/'ea-readonly-account-relay.service.d/90-engine-release.conf'
override.parent.mkdir(exist_ok=True)
if override.exists() and not (backup/'readonly-relay-override.conf').exists():shutil.copy2(override,backup/'readonly-relay-override.conf')
override.write_text(f'[Service]\nWorkingDirectory={release}/vps-mt5-service\n');override.chmod(0o644)
print('Release:',release,'Backup:',backup)
PY
chmod -R a-w "$release_dir"
python3 "$release_dir/infra/linux/management-canary.py" "$release_dir"
systemd-analyze verify /etc/systemd/system/ea-engine-gateway.service /etc/systemd/system/ea-engine-worker@.service /etc/systemd/system/ea-execution-gates.service
systemctl stop ea-engine-inventory.timer ea-engine-alerts.timer ea-engine-inventory.service ea-engine-alerts.service 2>/dev/null || true
systemctl daemon-reload
systemctl enable --now ea-engine-gateway.service ea-execution-gates.service
/opt/ea-cloud/infra/linux/.venv/bin/python "$release_dir/infra/linux/configure-private-enrollment.py"
systemctl daemon-reload
systemctl restart ea-private-provisioner.service ea-engine-gateway.service ea-execution-gates.service ea-readonly-account-relay.service ea-engine-management.service
python3 - <<'PYADAPTERS'
import json,subprocess
from pathlib import Path
for row in json.loads(Path('/etc/ea-cloud/adapter-monitor/accounts.json').read_text())['accounts']:
 subprocess.run(['systemctl','restart',row['adapter_unit']],check=True)
PYADAPTERS
systemctl reset-failed 'ea-engine-standby@*.service' 2>/dev/null || true
install -d -m 0700 /etc/ea-cloud/engine-accounts /var/lib/ea-cloud/engine-enrollment
install -d -m 0755 /etc/systemd/system/ea-engine-gateway.service.d
/opt/ea-cloud/infra/linux/.venv/bin/python "$release_dir/infra/provisioning/engine-enrollment.py" --enroll-existing-standby --consume-owned-inventory
python3 - <<'PYWORKERS'
import json,subprocess
from pathlib import Path
rows=json.loads(Path('/etc/ea-cloud/engine-router/registry.json').read_text())['accounts']
for row in rows:
 if row.get('standby') is True:subprocess.run(['systemctl','enable','--now','ea-engine-standby@'+row['alias']+'.service'],check=True)
PYWORKERS
systemctl enable --now ea-engine-enrollment.timer ea-engine-inventory.timer ea-engine-alerts.timer
systemctl start ea-engine-inventory.service ea-engine-alerts.service
systemctl is-active ea-engine-gateway ea-execution-gates ea-readonly-account-relay
