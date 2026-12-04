#!/usr/bin/env python3
"""Private, consistent recovery bundle for enrollment, encrypted credentials and journals."""
import datetime,fcntl,hashlib,json,os,pwd,shutil,sqlite3,stat,tarfile,tempfile,time,subprocess,re
from pathlib import Path

def main():
 if os.geteuid()!=0:raise ValueError('Root required')
 os.umask(0o077);lock=Path('/run/ea-engine-state-backup.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 base=Path('/var/backups/ea-cloud/engine-state');base.mkdir(mode=0o700,exist_ok=True)
 # Preserve every configured immutable runtime once, alongside private state.
 releases=base/'releases';releases.mkdir(mode=0o700,exist_ok=True);pinned=set()
 for unit,prop in [('ea-engine-management','ExecStart'),('ea-engine-gateway','WorkingDirectory'),('ea-engine-standby@deriv-demo','ExecStart'),('ea-copy-engine','ExecStart'),('ea-engine-inventory','ExecStart'),('ea-engine-state-backup','ExecStart')]:
  output=subprocess.check_output(['systemctl','show',unit,'--property='+prop,'--value'],text=True)
  pinned.update(re.findall(r'/opt/ea-cloud/releases/[a-zA-Z0-9_-]+',output))
 cfg=json.loads(Path('/etc/ea-cloud/private-provisioner/config.json').read_text());pinned.update(re.findall(r'/opt/ea-cloud/releases/[a-zA-Z0-9_-]+',cfg['driver']['path']))
 for name in sorted(pinned):
  source=Path(name)
  if source.is_symlink() or source.stat().st_uid!=0:raise ValueError('Untrusted release')
  archive=releases/(source.name+'.tar.gz')
  if not archive.exists():
   temporary=archive.with_suffix('.new')
   with tarfile.open(temporary,'w:gz') as tar:tar.add(source,arcname=source.name,recursive=True)
   with tarfile.open(temporary,'r:gz') as tar:tar.getmembers()
   os.replace(temporary,archive)
   archive.with_suffix(archive.suffix+'.sha256').write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+archive.name+'\n')
 with tempfile.TemporaryDirectory(prefix='.snapshot-',dir=base) as tmp:
  stage=Path(tmp);files=[];databases=[]
  roots=[Path('/etc/ea-cloud'),Path('/var/lib/ea-cloud/engine-enrollment'),Path('/var/lib/ea-cloud/private-provisioner')]
  candidates=[p for root in roots for p in root.rglob('*') if p.is_file()]
  candidates+=[Path('/var/lib/systemd/credential.secret')]
  for area in ('accounts','selfservice-accounts'):
   candidates+=list((Path('/var/lib/ea-cloud')/area).glob('*/engine-state.sqlite3*'))
  for source in sorted(set(candidates)):
   if source.is_symlink() or source.name.endswith(('.lock','-wal','-shm','-journal')):continue
   if not source.is_file():raise ValueError('Recovery input missing')
   target=stage/str(source).lstrip('/');target.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
   if source.suffix=='.sqlite3':
    reader=sqlite3.connect(source.as_uri()+'?mode=ro',uri=True,timeout=5);writer=sqlite3.connect(target);started=time.monotonic()
    try:
     def progress(*args):
      if time.monotonic()-started>20:raise TimeoutError('Database snapshot timeout')
     reader.backup(writer,pages=128,progress=progress,sleep=.05)
     if writer.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('Snapshot failed integrity check')
    finally:reader.close();writer.close()
    databases.append(str(source))
   else:shutil.copyfile(source,target)
   target.chmod(0o600);files.append(dict(path=str(source),source_mode=oct(source.stat().st_mode&511),source_uid=source.stat().st_uid,source_gid=source.stat().st_gid,sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
  identities=[dict(name=u.pw_name,uid=u.pw_uid,gid=u.pw_gid,home=u.pw_dir,shell=u.pw_shell) for u in pwd.getpwall() if u.pw_name.startswith('ea-account-')]
  (stage/'RECOVERY_MANIFEST.json').write_text(json.dumps(dict(observed_at=time.time(),files=files,consistent_sqlite_snapshots=databases,identities=identities,includes_systemd_host_key=True,contains_broker_secrets=True,terminal_binaries_included=False,offsite_verified=False),indent=2)+'\n')
  name=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');archive=base/(name+'.tar.gz');temporary=base/('.'+name+'.tar.gz')
  with tarfile.open(temporary,'w:gz') as tar:tar.add(stage,arcname='engine-state',recursive=True)
  with tarfile.open(temporary,'r:gz') as tar:
   for item in tar.getmembers():
    if item.isfile():
     body=tar.extractfile(item).read()
     if item.name.endswith('/RECOVERY_MANIFEST.json'):restored=json.loads(body)
   for entry in restored['files']:
    member=tar.getmember('engine-state/'+entry['path'].lstrip('/'))
    if hashlib.sha256(tar.extractfile(member).read()).hexdigest()!=entry['sha256']:raise ValueError('Archive verification failed')
  os.replace(temporary,archive);digest=hashlib.sha256(archive.read_bytes()).hexdigest();archive.with_suffix(archive.suffix+'.sha256').write_text(digest+'  '+archive.name+'\n')
  print(json.dumps(dict(archive=str(archive),sha256=digest,private_mode=oct(archive.stat().st_mode&511),files_verified=len(files),sqlite_snapshots=len(databases),host_key_included=True,archive_contents_verified=True,offsite_verified=False,terminal_binaries_included=False)))
if __name__=='__main__':main()
