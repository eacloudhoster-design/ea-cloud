#!/usr/bin/env python3
"""Consume one original authenticated account enrollment request; read-only only."""
import argparse,fcntl,json,os,subprocess,sys,time,tempfile,stat,select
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
 result=resource.snapshot('/var/lib/ea-cloud',minimum,config,growth_bytes=growth)
 resource_preflight.last=result
 return result['admit_new_account']

class HostBridge:
 def __init__(self,helper,persistent=False):self.helper,self.persistent,self.process=helper,persistent,None
 def call(self,action,timeout=35,**fields):
  payload=json.dumps(dict(action=action,**fields))
  if not self.persistent:
   r=subprocess.run(['node',str(self.helper)],input=payload.encode(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=timeout,check=True);value=json.loads(r.stdout)
  else:
   if self.process is None:self.process=subprocess.Popen(['node',str(self.helper),'--serve-enrollment'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
   try:
    self.process.stdin.write(payload+'\n');self.process.stdin.flush()
    if not select.select([self.process.stdout],[],[],timeout)[0]:raise TimeoutError('ENROLLMENT_HOST_TIMEOUT')
    line=self.process.stdout.readline()
    if len(line)>32768:raise ValueError('ENROLLMENT_HOST_RESULT_INVALID')
    value=json.loads(line)
   except (OSError,ValueError):
    self.close();raise # Never replay an uncertain command or consume its late reply.
  if not isinstance(value,dict) or value.get('error'):raise ValueError('ENROLLMENT_HOST_HELD')
  return value
 def close(self):
  if self.process is not None:
   self.process.stdin.close()
   try:self.process.wait(timeout=5)
   except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
   self.process.stdout.close();self.process=None

def refresh_master(helper,bridge=None):
 # Fair persistent cursor; failed verification never extends broker proof.
 state=Path('/var/lib/ea-cloud/private-provisioner/master-verification-cursor.json')
 saved={}
 if state.exists():
  m=state.lstat()
  if not stat.S_ISREG(m.st_mode) or m.st_uid!=0 or m.st_mode&0o077:raise ValueError('PRIVATE_VERIFICATION_CURSOR_REQUIRED')
  saved=json.loads(state.read_text())
 if time.time()<saved.get('next_check_at',0):return
 v=(bridge or HostBridge(helper)).call('refresh-master-verification',after=saved.get('after'))
 if type(v.get('refreshed')) is not bool:raise ValueError('MASTER_VERIFICATION_UNAVAILABLE')
 next_state=dict(after=v.get('checkedId') or saved.get('after'),next_check_at=time.time()+30)
 with tempfile.NamedTemporaryFile(dir=state.parent,delete=False) as f:
  os.fchmod(f.fileno(),0o600);f.write(json.dumps(next_state).encode());f.flush();os.fsync(f.fileno());scratch=f.name
 os.replace(scratch,state)
 if v['refreshed']:print(json.dumps(dict(event='master_broker_identity_reverified',executionEnabled=False)),flush=True)

def cycle(helper,bridge):
 # Evidence checks need no new terminal capacity or financial permission.
 try:
  v=bridge.call('reconcile-provisioning',timeout=20)
  if v.get('reconciled')==1:print(json.dumps(dict(event='readonly_enrollment_reconciled',credentials_required=True)),flush=True)
 except (subprocess.SubprocessError,ValueError,AttributeError,OSError):
  print(json.dumps(dict(event='readonly_reconciliation_unavailable')),flush=True)
 try:refresh_master(helper,bridge)
 except (subprocess.SubprocessError,ValueError,OSError):
  print(json.dumps(dict(event='master_verification_deferred',proof_extended=False)),flush=True)
 # Preserve the existing provisioner's closed-stop admission rule: keep queued
 # requests queued during an execution window, rather than failing their claim.
 if os.environ.get('EA_ISOLATED_READONLY_PROVISIONING')!='1' and not all((Path('/etc/ea-cloud/acceptance')/n).is_file() for n in ('XAUUSD.STOP','XAUUSD.CLEANUP_STOP')):return
 if not resource_preflight():
  if time.time()-getattr(cycle,'last_capacity_notice',0)>=30:
   try:bridge.call('defer-provisioning-capacity',timeout=20)
   except (ValueError,OSError,subprocess.SubprocessError):print(json.dumps(dict(event='capacity_notice_unavailable',queue_claimed=False)),flush=True)
   cycle.last_capacity_notice=time.time()
  print(json.dumps(dict(event='provisioning_capacity_deferred',reasons=getattr(resource_preflight,'last',{}).get('reasons',[]),queue_claimed=False,existing_accounts_affected=False)),flush=True);return
 v=bridge.call('provision-once',timeout=450)
 if not isinstance(v,dict) or type(v.get('processed')) is not bool or v.get('processed') and (v.get('executionEnabled') is not False or v.get('state') not in ('connected','awaiting_verification','review_required','queued','failed')):raise ValueError('ENROLLMENT_RESULT_UNCERTAIN')
 if v['processed']:print(json.dumps(dict(event='readonly_enrollment_transition',state=v['state'],executionEnabled=False)),flush=True)
 if v.get('processed') and v.get('state')=='connected':
  # Wake original-owner binding immediately; never grant or start execution.
  subprocess.run(['systemctl','start','--no-block','ea-engine-enrollment.service'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--helper',type=Path,required=True);p.add_argument('--serve',action='store_true');a=p.parse_args()
 if os.geteuid()!=0 or not str(a.helper).startswith('/opt/ea-cloud/releases/') or not a.helper.is_file():raise ValueError('PRIVATE_ENROLLMENT_HOST_REQUIRED')
 lock=Path('/run/ea-provisioning-intent-consumer.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 bridge=HostBridge(a.helper,a.serve)
 try:
  while True:
   cycle(a.helper,bridge)
   if not a.serve:break
   time.sleep(5)
 finally:bridge.close()
if __name__=='__main__':
 try:main()
 except Exception as error:
  import traceback
  print(json.dumps({'event':'readonly_enrollment_held','error_type':type(error).__name__,'frames':[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(error.__traceback__)]}),file=sys.stderr,flush=True)
  raise SystemExit('READONLY_ENROLLMENT_HELD: preserve original requests, credentials and account state') from None
