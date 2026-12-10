#!/usr/bin/env python3
"""Explicit review of a failed credential-free bootstrap. Preserve all old state; read-only only."""
import argparse,fcntl,hashlib,importlib.util,json,os,re,subprocess,sys,time,shutil,stat
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'vps-mt5-service'))
from session_authority import private_file
def protected_config(path):
 path=Path(path)
 for parent in [path.parent,*path.parent.parents]:
  m=parent.lstat()
  if not stat.S_ISDIR(m.st_mode) or stat.S_ISLNK(m.st_mode) or m.st_uid!=0 or m.st_mode&0o022:raise ValueError('ROOT_CONFIG_REQUIRED')
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb') as f:
  m=os.fstat(f.fileno())
  if not stat.S_ISREG(m.st_mode) or m.st_uid!=0 or m.st_mode&0o077 or m.st_size>4*1024**2:raise ValueError('PRIVATE_CONFIG_REQUIRED')
  return json.load(f)
class Recovery:
 def __init__(self,driver,helper,publish=None,*,reviewed_prepared=False):self.driver,self.helper,self.publish,self.reviewed_prepared=driver,helper,publish,reviewed_prepared
 def inspect(self,id):return self.helper('inspect-readonly-enrollment',requestId=id)
 def run(self,id):
  d=self.driver;d.gate();record=self.inspect(id)
  if record.get('executionEnabled') is not False:raise ValueError('READONLY_REQUEST_REQUIRED')
  lock=os.open(d.root/'allocator.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
  try:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   with d.db() as db:row=db.execute('SELECT account,owner,slot,state FROM allocations WHERE request=?',(id,)).fetchone()
   if not row or row[3]!='stopped_retained':raise ValueError('STOPPED_REVIEW_REQUIRED')
   slot=d.slot(row[2]);owner=json.loads(row[1]);home=Path(slot['home']);secrets=d.root/(slot['id']+'-credentials');descriptor=d.root/(slot['id']+'-enrollment.json')
   if owner!=[record['ownerKind'],record['ownerId']] or descriptor.exists() or not d.host.inactive(slot):raise ValueError('EARLY_BOOTSTRAP_FAILURE_REQUIRED')
   cfg=json.loads(d.host.decrypt('account.json',secrets/'account.json'));password=d.host.decrypt('broker-password',secrets/'broker-password');token=d.host.decrypt('api-token',secrets/'api-token')
   if cfg.get('enabled') is not False or cfg.get('execution_approved') is not False or (cfg['login'],cfg['server'],cfg['broker'],cfg['role'],cfg['account_mode'])!=(int(record['login']),record['server'],record['broker'],record['ownerKind'],record['accountMode']):raise ValueError('ORIGINAL_REQUEST_MISMATCH')
   if row[0]!=hashlib.sha256(json.dumps([str(cfg['login']),cfg['server']],sort_keys=True,separators=(',',':')).encode()).hexdigest():raise ValueError('ACCOUNT_MISMATCH')
   prefix=home/'wine'
   if not prefix.is_dir() or prefix.is_symlink():raise ValueError('RETAINED_PREFIX_REQUIRED')
   if shutil.disk_usage(home).free<2*1024**3:raise ValueError('COLD_RUNTIME_SPACE_REQUIRED')
   prepared=(home/'.runtime-prepared').is_file()
   if prepared and not self.reviewed_prepared:raise ValueError('PREPARED_RUNTIME_REVIEW_REQUIRED')
   prior=home/('wine.incomplete-'+str(time.time_ns()))
   d.host.verify_slot(slot);self.inspect(id);d.gate()
   # Original incomplete prefix remains in the same protected account home.
   if not prepared:prefix.rename(prior)
   with d.db() as db:db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(id,'operator_reviewed_early_bootstrap',time.time()))
   try:
    print(json.dumps({'event':'reviewed_bootstrap_start','executionEnabled':False}),flush=True)
    d.host.start(slot,secrets);proof=d.host.snapshot(slot,token)
    spec=importlib.util.spec_from_file_location('review_driver',Path(__file__).with_name('dedicated-worker-driver.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    actual=proof.get('account',{}).get('mode')
    if actual not in ('demo','live') or (cfg['account_mode']!='auto' and cfg['account_mode']!=actual) or (actual=='live' and d.config.get('allow_live_readonly') is not True):raise ValueError('BROKER_MODE_MISMATCH')
    m.verify_proof(proof,cfg['login'],cfg['server'],actual);self.inspect(id);d.gate()
    if cfg['account_mode']=='auto':
     cfg['account_mode']=actual;updated=secrets/'account-mode-reconciled.json';d.host.encrypt('account.json',m.canonical(cfg),updated);os.replace(updated,secrets/'account.json')
    m.save(descriptor,{'requestId':id,'owner':owner,'slot':slot['id'],'broker':cfg['broker'],'login':cfg['login'],'server':cfg['server'],'role':cfg['role'],'url':'http://127.0.0.1:'+str(slot['port']),'credentials':str(secrets),'executionEnabled':False,'accountMode':cfg['account_mode']})
    d.host.persist(slot,True)
    with d.db() as db:db.execute("UPDATE allocations SET state='verified_readonly' WHERE request=?",(id,));db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(id,'operator_reconciled_readonly_proof',time.time()))
    result=self.helper('finalize-readonly-enrollment',requestId=id,password=password)
    if result.get('connected') is not True or result.get('executionEnabled') is not False:raise ValueError('OWNER_BINDING_UNAVAILABLE')
    if self.publish:self.publish(id,cfg['account_mode'])
    return {'requestId':id,'state':'connected','executionEnabled':False,'original_prefix_retained':True,'orders_submitted':0}
   except BaseException:
    d.host.stop(slot)
    with d.db() as db:db.execute("UPDATE allocations SET state='stopped_retained' WHERE request=?",(id,));db.execute('INSERT INTO audit(request,event,observed) VALUES(?,?,?)',(id,'reconciliation_held_stopped',time.time()))
    raise
  finally:os.close(lock)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--request-id',required=True);p.add_argument('--review-prepared-runtime',action='store_true');p.add_argument('--helper',required=True,type=Path);a=p.parse_args()
 if os.geteuid()!=0 or not re.fullmatch('[0-9a-f-]{36}',a.request_id) or not str(a.helper.resolve()).startswith('/opt/ea-cloud/releases/'):raise ValueError('ROOT_REVIEW_REQUIRED')
 cfg=protected_config('/etc/ea-cloud/private-provisioner/worker-driver.json')
 spec=importlib.util.spec_from_file_location('review_driver',Path(__file__).with_name('dedicated-worker-driver.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 def helper(action,**fields):
  r=subprocess.run(['node',str(a.helper)],input=json.dumps({'action':action,**fields}).encode(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=90)
  v=json.loads(r.stdout)
  if r.returncode or not isinstance(v,dict) or v.get('error'):raise ValueError('ORIGINAL_OWNER_REQUEST_UNAVAILABLE')
  return v
 def publish(id,mode):
  service=json.loads(private_file(Path('/etc/ea-cloud/private-provisioner/config.json')));state=Path(service['root'])
  done=state/(id+'.done.json')
  if not done.exists():m.save(done,{'requestId':id,'state':'worker_prepared','accountMode':mode,'executionEnabled':False})
  stopped=state/(id+'.stopped.json')
  if stopped.exists():stopped.rename(state/(id+'.stopped-reconciled-'+str(time.time_ns())+'.json'))
 print(json.dumps(Recovery(m.Driver(cfg,m.SystemdHost(cfg)),helper,publish,reviewed_prepared=a.review_prepared_runtime).run(a.request_id)),flush=True)
if __name__=='__main__':
 try:main()
 except Exception:raise SystemExit('READONLY_RECONCILIATION_HELD: preserve account files and stops; no orders authorized') from None
