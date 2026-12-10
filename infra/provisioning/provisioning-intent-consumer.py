#!/usr/bin/env python3
"""Consume one original authenticated account enrollment request; read-only only."""
import argparse,fcntl,json,os,subprocess,sys,time,tempfile,stat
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

def refresh_master(helper):
 # Fair persistent cursor; failed verification never extends broker proof.
 state=Path('/var/lib/ea-cloud/private-provisioner/master-verification-cursor.json')
 saved={}
 if state.exists():
  m=state.lstat()
  if not stat.S_ISREG(m.st_mode) or m.st_uid!=0 or m.st_mode&0o077:raise ValueError('PRIVATE_VERIFICATION_CURSOR_REQUIRED')
  saved=json.loads(state.read_text())
 if time.time()<saved.get('next_check_at',0):return
 r=subprocess.run(['node',str(helper)],input=json.dumps(dict(action='refresh-master-verification',after=saved.get('after'))).encode(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=35,check=True)
 v=json.loads(r.stdout)
 if type(v.get('refreshed')) is not bool:raise ValueError('MASTER_VERIFICATION_UNAVAILABLE')
 next_state=dict(after=v.get('checkedId') or saved.get('after'),next_check_at=time.time()+30)
 with tempfile.NamedTemporaryFile(dir=state.parent,delete=False) as f:
  os.fchmod(f.fileno(),0o600);f.write(json.dumps(next_state).encode());f.flush();os.fsync(f.fileno());scratch=f.name
 os.replace(scratch,state)
 if v['refreshed']:print(json.dumps(dict(event='master_broker_identity_reverified',executionEnabled=False)),flush=True)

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
 try:refresh_master(a.helper)
 except (subprocess.SubprocessError,ValueError,OSError):
  print(json.dumps(dict(event='master_verification_deferred',proof_extended=False)),flush=True)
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
