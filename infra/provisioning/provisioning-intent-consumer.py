#!/usr/bin/env python3
"""Consume one original authenticated account enrollment request; read-only only."""
import argparse,fcntl,json,os,subprocess,sys
from pathlib import Path

def resource_preflight():
 import importlib.util
 spec=importlib.util.spec_from_file_location('ea_provisioning_resources',Path(__file__).with_name('resource-admission.py'))
 resource=importlib.util.module_from_spec(spec);spec.loader.exec_module(resource)
 # Include first-boot Wine growth before claiming. With no image selected yet,
 # admit only if at least one pinned broker image can fit; the driver rechecks
 # the actual selected image under its serialized allocation lock.
 config=json.loads(Path('/etc/ea-cloud/private-provisioner/worker-driver.json').read_text())
 images={row['image'] for row in config.get('dynamic_images',{}).values()}
 if not images:return False
 minimum=min(sum(p.stat().st_size for p in Path(image).rglob('*') if p.is_file()) for image in images)
 growth=max(2*1024**3,int(config.get('wine_bootstrap_growth_bytes',2*1024**3)))
 return resource.snapshot('/var/lib/ea-cloud',minimum,config,growth_bytes=growth)['admit_new_account']

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--helper',type=Path,required=True);a=p.parse_args()
 if os.geteuid()!=0 or not str(a.helper).startswith('/opt/ea-cloud/releases/') or not a.helper.is_file():raise ValueError('PRIVATE_ENROLLMENT_HOST_REQUIRED')
 lock=Path('/run/ea-provisioning-intent-consumer.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 # Evidence checks need no new terminal capacity or financial permission.
 try:
  r=subprocess.run(['node',str(a.helper)],input=b'{"action":"reconcile-provisioning"}',stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20,check=True)
  v=json.loads(r.stdout)
  if v.get('reconciled')==1:print(json.dumps(dict(event='readonly_enrollment_reconciled',credentials_required=True)),flush=True)
 except (subprocess.SubprocessError,ValueError,AttributeError):
  print(json.dumps(dict(event='readonly_reconciliation_unavailable')),flush=True)
 # Preserve the existing provisioner's closed-stop admission rule: keep queued
 # requests queued during an execution window, rather than failing their claim.
 if os.environ.get('EA_ISOLATED_READONLY_PROVISIONING')!='1' and not all((Path('/etc/ea-cloud/acceptance')/n).is_file() for n in ('XAUUSD.STOP','XAUUSD.CLEANUP_STOP')):return
 if not resource_preflight():
  print(json.dumps(dict(event='provisioning_capacity_deferred',queue_claimed=False,existing_accounts_affected=False)),flush=True);return
 r=subprocess.run(['node',str(a.helper)],input=b'{"action":"provision-once"}',stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=450,check=True)
 v=json.loads(r.stdout)
 if not isinstance(v,dict) or type(v.get('processed')) is not bool or v.get('processed') and (v.get('executionEnabled') is not False or v.get('state') not in ('connected','awaiting_verification','review_required','queued','failed')):raise ValueError('ENROLLMENT_RESULT_UNCERTAIN')
 if v['processed']:print(json.dumps(dict(event='readonly_enrollment_transition',state=v['state'],executionEnabled=False)),flush=True)
if __name__=='__main__':
 try:main()
 except Exception:raise SystemExit('READONLY_ENROLLMENT_HELD: preserve original requests, credentials and account state') from None
