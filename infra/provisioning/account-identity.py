#!/usr/bin/env python3
"""Narrow root identity helper. No passwords, broker access or account activation."""
import os,pwd,re,subprocess,sys
from pathlib import Path

def main(alias):
 if os.geteuid()!=0 or not re.fullmatch(r'ss-[a-f0-9]{18}',alias):raise ValueError('Invalid managed identity')
 parent=Path('/var/lib/ea-cloud/selfservice-accounts');m=parent.lstat()
 if parent.is_symlink() or m.st_uid!=0 or m.st_mode&0o022:raise ValueError('Untrusted parent')
 home=parent/alias;name='ea-account-'+alias
 try:user=pwd.getpwnam(name)
 except KeyError:
  if home.exists():raise ValueError('Unexpected existing account home')
  subprocess.run(['/usr/sbin/useradd','--system','--user-group','--home-dir',str(home),'--shell','/usr/sbin/nologin',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=10)
  user=pwd.getpwnam(name)
 if user.pw_dir!=str(home) or user.pw_uid==0 or user.pw_shell!='/usr/sbin/nologin':raise ValueError('Identity mismatch')
if __name__=='__main__':
 try:
  if len(sys.argv)!=2:raise ValueError()
  main(sys.argv[1])
 except Exception:raise SystemExit('MANAGED_IDENTITY_CREATION_HELD') from None
