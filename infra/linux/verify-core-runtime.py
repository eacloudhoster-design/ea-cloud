#!/usr/bin/env python3
"""Read-only deployment/dependency audit. Never grants, restarts or sends orders."""
import argparse,hashlib,json,os,re,subprocess,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
COMPONENTS=['ea-engine-management','ea-private-provisioner','ea-provisioning-intent-consumer','ea-engine-gateway','ea-readonly-account-relay','ea-bot-session-controller','ea-bot-stop-controller','ea-scanner-session-controller','ea-bot-readiness-controller','ea-copy-engine','ea-engine-enrollment']
def show(unit):
 r=subprocess.run(['systemctl','show',unit,'-p','ActiveState','-p','MainPID','-p','ExecStart','-p','FragmentPath','-p','Requires','-p','WorkingDirectory'],check=True,capture_output=True,text=True,timeout=10)
 return dict(line.split('=',1) for line in r.stdout.splitlines() if '=' in line)
def dynamic_dependency_errors(alias,properties):
 required=properties.get('Requires','').split();errors=[]
 for prefix in ['ea-account-display@','ea-account-terminal@']:
  for dependency in required:
   if dependency.startswith(prefix):errors.append('LEGACY_STATIC_DEPENDENCY:'+dependency)
 for prefix in ['ea-selfservice-display@','ea-selfservice-terminal@']:
  if prefix+alias+'.service' not in required:errors.append('MISSING_DYNAMIC_DEPENDENCY:'+prefix+alias)
 for dependency in required:
  if dependency.startswith(('ea-selfservice-display@','ea-selfservice-terminal@')) and not dependency.endswith('@'+alias+'.service'):errors.append('FOREIGN_ACCOUNT_DEPENDENCY:'+dependency)
 if 'ea-execution-gates.service' not in required:errors.append('EXECUTION_GATE_DEPENDENCY_MISSING:'+alias)
 return errors

def collect(expected_commit=None):
 errors=[];components=[];files={}
 for name in COMPONENTS:
  v=show(name);pid=int(v.get('MainPID','0'));references=re.findall(r'/[^ ;{}]*\.(?:py|mjs|cjs)(?=\s|;|$)',v.get('ExecStart',''))
  if name!='ea-engine-enrollment' and v.get('ActiveState')!='active':errors.append('SERVICE_NOT_ACTIVE:'+name)
  if pid:
   try:
    actual=Path('/proc')/str(pid)/'cmdline';args=actual.read_bytes().decode().split('\0')
    if any(path not in args for path in references):errors.append('RUNNING_SELECTOR_MISMATCH:'+name)
   except OSError:errors.append('PROCESS_PROOF_UNAVAILABLE:'+name)
  for path in references:
   try:files[path]=hashlib.sha256(Path(path).read_bytes()).hexdigest()
   except OSError:errors.append('RELEASE_FILE_UNAVAILABLE:'+path)
  components.append({'unit':name,'active':v.get('ActiveState'),'pid':pid,'fragment':v.get('FragmentPath'),'entry_files':references,'working_directory':v.get('WorkingDirectory')})
  if name=='ea-engine-management':
   launchers=[p for p in references if p.endswith('management-provisioning-launch.mjs')]
   if len(launchers)!=1 or "process.env.MT5_PROVISIONING_CONSUMER='0'" not in Path(launchers[0]).read_text():errors.append('COMPETING_MANAGEMENT_CONSUMER_NOT_EXCLUDED')
 if subprocess.run(['systemctl','is-enabled','--quiet','ea-provisioning-intent-consumer.service']).returncode:errors.append('PROVISIONER_NOT_PERSISTENT')
 bindings=json.loads(Path('/etc/ea-cloud/engine-router/registry.json').read_text())['accounts'];dynamic=[]
 for binding in bindings:
  alias=binding.get('alias','')
  if not re.fullmatch('[a-z][a-z0-9-]{0,47}',alias):errors.append('INVALID_REGISTERED_ALIAS');continue
  host=json.loads((Path('/etc/ea-cloud/engine-accounts')/alias/'host.json').read_text())
  if Path(host['home']).parent!=Path('/var/lib/ea-cloud/selfservice-accounts'):continue
  v=show('ea-engine-worker@'+alias);errors.extend(dynamic_dependency_errors(alias,v));dynamic.append({'alias':alias,'fragment':v.get('FragmentPath'),'requires':v.get('Requires')})
  for path in [v.get('FragmentPath'),str(Path('/etc/systemd/system')/('ea-engine-worker@'+alias+'.service.d/20-dynamic-host.conf'))]:
   if path and Path(path).is_file():files[path]=hashlib.sha256(Path(path).read_bytes()).hexdigest()
 configured=set(re.findall(r'id:\s*"([a-z]+)"',(ROOT/'lib/mt5-ui/supported-brokers.mjs').read_text()));private=json.loads(Path('/etc/ea-cloud/private-provisioner/worker-driver.json').read_text());provisioned=set(private.get('dynamic_images',{}))
 if not configured or configured!=provisioned:errors.append('BROKER_REGISTRY_PROFILE_MISMATCH')
 release={}
 if expected_commit:
  for path in ['/api/release','/build-info.json']:
   try:
    request=urllib.request.Request('https://eacloudhoster.online'+path+'?audit='+str(time.time_ns()),headers={'User-Agent':'EACloud-Person2-NonFinancial-Verification/1.0','Cache-Control':'no-cache'})
    with urllib.request.urlopen(request,timeout=20) as response:release[path]=json.load(response).get('commit')
    if release[path]!=expected_commit:errors.append('HOSTED_RELEASE_MISMATCH:'+path)
   except Exception:errors.append('HOSTED_RELEASE_UNAVAILABLE:'+path)
 for component in components:
  for entry in component['entry_files']:
   parts=Path(entry).parts
   if 'releases' not in parts:continue
   release_root=Path(*parts[:parts.index('releases')+2])
   for directory in [release_root/'vps-mt5-service',release_root/'infra/provisioning']:
    if directory.is_dir():
     for file in directory.iterdir():
      if file.is_file() and file.suffix in ('.py','.cjs','.mjs'):files[str(file)]=hashlib.sha256(file.read_bytes()).hexdigest()
 private_service=json.loads(Path('/etc/ea-cloud/private-provisioner/config.json').read_text())
 for key in ['driver','statusDriver']:
  driver=private_service.get(key)
  if driver:
   path=driver['path'];actual=hashlib.sha256(Path(path).read_bytes()).hexdigest();files[path]=actual
   if actual!=driver['sha256']:errors.append('PINNED_DRIVER_HASH_MISMATCH:'+key)
 return {'observed_at':time.time(),'configuration_verified':not errors,'execution_readiness_claimed':False,'errors':errors,'components':components,'dynamic_workers':dynamic,'supported_brokers':sorted(configured),'file_sha256':files,'hosted_releases':release,'financial_orders':0}

def reviewed_component_hashes(files):
 # New self-service accounts legitimately add generated instance files. Their
 # effective ownership dependencies are checked above, independent of releases.
 # Pin every other selected component file; do not turn enrollment into a
 # manual manifest update for each new customer.
 return {path:digest for path,digest in files.items() if not re.fullmatch(r'/etc/systemd/system/ea-engine-worker@ss-[a-z0-9]{1,20}\.service(?:\.d/20-dynamic-host\.conf)?',path)}

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--expected-commit');p.add_argument('--output',type=Path);p.add_argument('--manifest',type=Path);p.add_argument('--write-manifest',action='store_true');a=p.parse_args()
 if os.geteuid()!=0:raise SystemExit('ROOT_READ_ONLY_AUDIT_REQUIRED')
 result=collect(a.expected_commit)
 if a.manifest and not a.write_manifest:
  expected=json.loads(a.manifest.read_text())['file_sha256']
  if reviewed_component_hashes(expected)!=reviewed_component_hashes(result['file_sha256']):result['errors'].append('REVIEWED_RELEASE_MANIFEST_DRIFT');result['configuration_verified']=False
 payload=json.dumps(result,indent=2)
 if a.output:a.output.write_text(payload);a.output.chmod(0o600)
 if a.write_manifest:
  if not a.manifest or not result['configuration_verified']:raise SystemExit('CANNOT_RECORD_UNVERIFIED_RELEASE')
  a.manifest.write_text(payload);a.manifest.chmod(0o600)
 print(json.dumps({k:result[k] for k in ['configuration_verified','errors','supported_brokers','hosted_releases','financial_orders']}))
 raise SystemExit(0 if result['configuration_verified'] else 1)
if __name__=='__main__':main()
