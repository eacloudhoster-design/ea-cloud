#!/usr/bin/env python3
"""Safety only: arm bounded restoration of existing global stops; never clear them."""
import argparse,base64,fcntl,json,os,secrets,stat,subprocess,sys,time,datetime
from pathlib import Path
NAMES=('XAUUSD.STOP','XAUUSD.CLEANUP_STOP')
class Restoration:
 def __init__(self,state=Path('/var/lib/ea-cloud/demo-stop-restoration'),stops=Path('/etc/ea-cloud/acceptance'),run=subprocess.run,boot=None):
  self.root,self.stops,self.run=state,stops,run;self.boot=boot or Path('/proc/sys/kernel/random/boot_id').read_text().strip()
 def protected(self):
  if os.geteuid()!=0:raise ValueError('ROOT_RESTORATION_REQUIRED')
  self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
  for p in (self.root,self.stops):
   m=p.lstat()
   if not stat.S_ISDIR(m.st_mode) or stat.S_ISLNK(m.st_mode) or m.st_uid!=0 or m.st_mode&0o022:raise ValueError('PROTECTED_STOP_ROOT_REQUIRED')
 def read(self,path):
  fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
  with os.fdopen(fd,'rb') as f:
   m=os.fstat(f.fileno())
   if not stat.S_ISREG(m.st_mode) or m.st_uid!=0 or m.st_mode&0o022 or m.st_size>16384:raise ValueError('PROTECTED_STOP_STATE_REQUIRED')
   return f.read(),stat.S_IMODE(m.st_mode)
 def write_state(self,path,v):
  temp=self.root/('.state-'+secrets.token_hex(8));fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
  with os.fdopen(fd,'w') as f:json.dump(v,f);f.flush();os.fsync(f.fileno())
  os.replace(temp,path);fd=os.open(self.root,os.O_RDONLY);os.fsync(fd);os.close(fd)
 def state(self):
  p=self.root/'armed.json'
  if not p.exists():return None
  raw,mode=self.read(p)
  if mode&0o077:raise ValueError('PRIVATE_STOP_STATE_REQUIRED')
  v=json.loads(raw)
  if v.get('protocol')!='ea-stop-restoration-v1' or set(v.get('stops',{}))!=set(NAMES):raise ValueError('STOP_STATE_REVIEW_REQUIRED')
  return v
 def restore(self,reason,boot_only=False):
  v=self.state()
  if not v or boot_only and v['boot_id']==self.boot:return {'restored':False,'armed':bool(v)}
  for name in NAMES:
   p=self.stops/name;s=v['stops'][name]
   temporary=self.stops/('.restore-'+secrets.token_hex(12))
   fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
   try:
    with os.fdopen(fd,'wb') as f:f.write(base64.b64decode(s['content'],validate=True));os.fchmod(f.fileno(),s['mode']);f.flush();os.fsync(f.fileno())
    try:os.link(temporary,p,follow_symlinks=False)
    except FileExistsError:self.read(p) # Never overwrite another operator's newer stop.
   finally:temporary.unlink()
  directory=os.open(self.stops,os.O_RDONLY);os.fsync(directory);os.close(directory)
  v.update(restored_at=time.time(),reason=reason);self.write_state(self.root/('restored-'+v['id']+'.json'),v);(self.root/'armed.json').unlink()
  self.run(['systemctl','stop','ea-demo-stop-deadline.timer'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
  return {'restored':True,'armed':False,'reason':reason,'stops_cleared':False,'orders_submitted':0}
 def arm(self,seconds):
  if type(seconds) is not int or not 1<=seconds<=3600 or self.state():raise ValueError('BOUNDED_NEW_STOP_WINDOW_REQUIRED')
  active=self.run(['systemctl','list-units','ea-engine-worker@*.service','--state=active','--no-legend'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True)
  if active.stdout.strip():raise ValueError('EXCLUSIVE_ACCEPTANCE_WINDOW_REQUIRED')
  snapshots={}
  for name in NAMES:
   content,mode=self.read(self.stops/name);snapshots[name]={'content':base64.b64encode(content).decode(),'mode':mode}
  v={'protocol':'ea-stop-restoration-v1','id':secrets.token_hex(12),'boot_id':self.boot,'armed_at':time.time(),'expires_at':time.time()+seconds,'stops':snapshots}
  self.write_state(self.root/'armed.json',v)
  calendar=datetime.datetime.fromtimestamp(v['expires_at'],datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
  try:self.run(['systemd-run','--quiet','--collect','--unit=ea-demo-stop-deadline','--on-active='+str(seconds)+'s','--on-calendar='+calendar,'--timer-property=Persistent=yes','--timer-property=AccuracySec=1s','-p','UMask=0077','-p','NoNewPrivileges=yes','-p','Restart=on-failure','-p','RestartSec=1s','/usr/bin/python3',str(Path(__file__).resolve()),'--restore'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
  except Exception:self.restore('timer_setup_failed');raise ValueError('STOP_RESTORATION_TIMER_REQUIRED') from None
  return {'armed':True,'seconds':seconds,'expires_at':v['expires_at'],'stops_cleared':False,'execution_authorized':False,'orders_submitted':0}
def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--arm',type=int,metavar='SECONDS');g.add_argument('--restore',action='store_true');g.add_argument('--restore-on-boot',action='store_true');a=p.parse_args();r=Restoration();r.protected()
 with (r.root/'lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);v=r.arm(a.arm) if a.arm is not None else r.restore('boot' if a.restore_on_boot else 'deadline_or_operator',boot_only=a.restore_on_boot);print(json.dumps(v),flush=True)
if __name__=='__main__':
 try:main()
 except Exception:raise SystemExit('STOP_RESTORATION_HELD: preserve global stops; do not begin an execution window') from None
