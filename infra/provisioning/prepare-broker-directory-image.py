#!/usr/bin/env python3
"""Root-reviewed public broker assets only; never copy account profiles or Wine state."""
import argparse,hashlib,json,os,shutil,stat,tempfile
from pathlib import Path
ALLOWED={'deriv','exness','justmarkets','xm','rcg','puprime'}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def publish(broker,base,directory,compiler,root):
 if broker not in ALLOWED:raise ValueError('BROKER_NOT_CONFIGURED')
 base,directory,compiler,root=map(Path,(base,directory,compiler,root))
 if not base.resolve().is_relative_to(root.resolve()) or base.is_symlink():raise ValueError('REVIEWED_BASE_REQUIRED')
 # servers.dat contains public broker endpoints. accounts.dat, credentials,
 # settings, certificates, profiles, strategy files and prefixes are excluded.
 if directory.name!='servers.dat' or directory.is_symlink() or not 0<directory.stat().st_size<8*1024**2:raise ValueError('PUBLIC_DIRECTORY_REQUIRED')
 if compiler.is_symlink() or not compiler.read_bytes().startswith(b'MZ'):raise ValueError('REVIEWED_COMPILER_REQUIRED')
 version=hashlib.sha256((broker+digest(directory)+digest(compiler)+digest(base/'terminal/terminal64.exe')).encode()).hexdigest()[:16]
 target=root/('mt5-'+broker+'-directory-'+version)
 if target.exists():raise ValueError('IMMUTABLE_PROFILE_EXISTS')
 target.mkdir(mode=0o755);shutil.copytree(base/'python',target/'python',copy_function=os.link)
 # Hard links stay exclusively inside root-owned approved images.
 (target/'terminal/Config').mkdir(parents=True)
 os.link(base/'terminal/terminal64.exe',target/'terminal/terminal64.exe')
 license=base/'terminal/Config/terminal.lic'
 if license.is_file():os.link(license,target/'terminal/Config/terminal.lic')
 shutil.copyfile(directory,target/'terminal/Config/servers.dat')
 compiler_base=root/('metaeditor-'+digest(compiler)+'.exe')
 if not compiler_base.exists():shutil.copyfile(compiler,compiler_base);compiler_base.chmod(0o444)
 if compiler_base.stat().st_uid!=0 or compiler_base.stat().st_mode&0o022 or digest(compiler_base)!=digest(compiler):raise ValueError('PRIVATE_COMPILER_REQUIRED')
 os.link(compiler_base,target/'terminal/MetaEditor64.exe')
 manifest={str(p.relative_to(target)):digest(p) for p in target.rglob('*') if p.is_file()}
 proof={'broker':broker,'image':str(target),'manifest':manifest,'public_directory_sha256':digest(directory),'compiler_sha256':digest(compiler),'account_profiles_or_prefixes_copied':False,'broker_authentication_verified':False}
 Path(str(target)+'.manifest.json').write_text(json.dumps(proof,indent=2)+'\n')
 return proof
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--broker',required=True,choices=sorted(ALLOWED));p.add_argument('--base',required=True,type=Path);p.add_argument('--public-directory',required=True,type=Path);p.add_argument('--compiler',required=True,type=Path);a=p.parse_args()
 if os.geteuid()!=0:raise SystemExit('ROOT_REVIEW_REQUIRED')
 print(json.dumps(publish(a.broker,a.base,a.public_directory,a.compiler,Path('/opt/ea-cloud/approved-clean-images'))))
