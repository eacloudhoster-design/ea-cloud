#!/usr/bin/env python3
"""Pin existing non-trading provisioner and status proxy to a reviewed release."""
import hashlib,json,os,secrets,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'provisioning'))
# Hyphenated CLI module imported explicitly; root paths never come from HTTP.
import importlib.util
spec=importlib.util.spec_from_file_location('enrollment',Path(__file__).resolve().parents[1]/'provisioning/engine-enrollment.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def main():
 if os.geteuid()!=0:raise ValueError()
 release=Path(__file__).resolve().parents[2];backup=Path('/var/backups/ea-cloud')/release.name;backup.mkdir(mode=0o700,exist_ok=True)
 root=Path('/etc/ea-cloud/private-provisioner')
 for name in ('config.json','worker-driver.json'):
  target=backup/('provisioner-'+name)
  if not target.exists():shutil.copy2(root/name,target)
 relay=Path('/etc/ea-cloud/readonly-relay/registry.json')
 if not (backup/'readonly-registry.json').exists():shutil.copy2(relay,backup/'readonly-registry.json')
 cfg=json.loads((root/'config.json').read_text());driver=json.loads((root/'worker-driver.json').read_text());driver.pop('max_active_workers',None)
 # Reuse pinned sanitized images. Broker/server proof is still mandatory before
 # allocation success; dynamic provisioning does not claim a successful login.
 templates={}
 for slot in driver['slots']:templates[slot['broker']]={'image':slot['image'],'manifest':slot['manifest']}
 # The six accepted broker runtimes use the same verified core executable.
 # Reuse that already-sanitized image only when the binary hash matches exactly.
 monitor=json.loads(Path('/etc/ea-cloud/adapter-monitor/accounts.json').read_text())
 for row in monitor['accounts']:
  binary=Path('/var/lib/ea-cloud/accounts')/row['alias']/'terminal/terminal64.exe'
  digest=hashlib.sha256(binary.read_bytes()).hexdigest()
  image=next((s for s in driver['slots'] if s['manifest'].get('terminal/terminal64.exe')==digest),None)
  if row['broker'] not in templates and image is not None:templates[row['broker']]={'image':image['image'],'manifest':image['manifest']}
 driver['dynamic_images']=templates;driver['allow_live_readonly']=True
 m.atomic(root/'worker-driver.json',driver)
 for key,name in [('driver','dedicated-worker-driver.py'),('statusDriver','read-account-status.py')]:
  path=release/'infra/provisioning'/name;cfg[key]={'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
 cfg['allowLiveReadonly']=True
 token=root/'status-token'
 if not token.exists():m.atomic(token,(secrets.token_hex(32)+'\n').encode())
 cfg['statusTokenFile']=str(token);m.atomic(root/'config.json',cfg)
 r=json.loads(relay.read_text());r['self_service_status_proxy']=True;m.atomic(relay,r)
 overrides={
  'ea-private-provisioner.service.d/90-engine-release.conf':'[Service]\nExecStart=\nExecStart=/usr/bin/node '+str(release/'infra/provisioning/private-service.cjs')+'\n',
  'ea-readonly-account-relay.service.d/91-selfservice-status.conf':'[Service]\nLoadCredential=provisioner-status-token:'+str(token)+'\n',
  'ea-engine-management.service.d/90-private-provisioning.conf':'[Service]\nEnvironment=EA_RELEASE_COMMIT='+json.loads((release/'RELEASE_MANIFEST.json').read_text())['commit']+'\nSupplementaryGroups=ea-engine-api\nLoadCredential=engine-router-token:/etc/ea-cloud/engine-router/router-token\nLoadCredential=provisioner-token:'+str(root/'token')+'\nExecStart=\nExecStart=/usr/bin/node '+str(release/'infra/linux/management-provisioning-launch.mjs')+'\n'
 }
 overrides['ea-engine-worker@jm-demo.service.d/90-terminal-identity.conf']='[Unit]\nRequires=\nRequires=ea-account-display@jm-demo.service ea-jm-demo-terminal.service ea-execution-gates.service\nAfter=\nAfter=network-online.target ea-account-display@jm-demo.service ea-jm-demo-terminal.service ea-execution-gates.service\nConflicts=ea-jm-demo-readonly-api.service\n'
 for kind in ('worker','standby'):
  name='ea-engine-'+kind+'@jm-demo.service.d/91-account-environment.conf'
  overrides[name]='[Service]\nEnvironmentFile=\nEnvironmentFile=/etc/ea-cloud/accounts/jm-demo.env\nEnvironmentFile=/etc/ea-cloud/engine-accounts/jm-demo/runtime.env\n'
 for row in monitor['accounts']:
  overrides[row['adapter_unit']+'.d/zz-engine-readonly-runtime.conf']='[Service]\nExecStart=\nExecStart=/usr/bin/python3 '+str(release/'infra/linux/wine-readonly-api.py')+'\n'
 for name,text in overrides.items():
  p=Path('/etc/systemd/system')/name;p.parent.mkdir(exist_ok=True)
  prior=backup/('before-'+name.replace('/','-'))
  if p.exists() and not prior.exists():shutil.copy2(p,prior)
  m.atomic(p,text.encode(),0o644)
 print(json.dumps({'private_provisioner_pinned':True,'dynamic_image_brokers':sorted(templates),'fixed_account_count_cap_removed':True,'live_readonly_supported':True,'execution_enabled':False}))
if __name__=='__main__':
 try:main()
 except Exception:raise SystemExit('PRIVATE_ENROLLMENT_CONFIGURATION_HELD') from None
