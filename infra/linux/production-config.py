#!/usr/bin/env python3
"""Root-only interactive operational credentials; never accepts secrets in argv."""
import argparse,fcntl,getpass,hashlib,json,os,re,secrets,shlex,shutil,signal,stat,subprocess,tempfile,time
from pathlib import Path
from urllib.parse import urlsplit

def atomic_private(path,body):
    path=Path(path);path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if path.exists():
        if path.is_symlink() or path.stat().st_uid!=0:raise ValueError('Untrusted existing configuration')
        # Preserve an existing binding before replacement; never print its values.
        backup=path.with_name(path.name+'.before-'+str(time.time_ns()))
        fd=os.open(backup,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as stream:stream.write(path.read_bytes())
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'w') as stream:stream.write(body);stream.flush();os.fsync(stream.fileno())
        os.chmod(tmp,0o600);os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def environment(values):
    if any('\n' in str(v) or '\r' in str(v) for v in values.values()):raise ValueError('Multiline settings forbidden')
    return ''.join(k+'='+shlex.quote(str(v))+'\n' for k,v in values.items())

def remote_repository(value):
    if not value.startswith(('s3:https://','rest:https://')):raise ValueError('HTTPS S3 or REST repository required')
    parsed=urlsplit(value.split(':',1)[1])
    if not parsed.hostname or parsed.hostname in ('localhost','127.0.0.1','::1') or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('Use remote endpoint without embedded credentials or URL parameters')
    return value

def b2_repository(endpoint,bucket):
    endpoint=endpoint.strip().removeprefix('https://').rstrip('/')
    if not re.fullmatch(r's3\.[a-z0-9-]+\.backblazeb2\.com',endpoint):raise ValueError('Copy the Backblaze S3 endpoint hostname')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{1,61}[a-z0-9]',bucket):raise ValueError('Use a DNS-compatible private bucket name')
    return remote_repository('s3:https://'+endpoint+'/'+bucket+'/production')

class VerificationFailed(RuntimeError):pass

def verification_error(stderr):
    text=stderr.lower()
    if 'already locked' in text:return 'REPOSITORY_LOCKED_REVIEW_PROCESS'
    if 'wrong password' in text or 'no key found' in text:return 'REPOSITORY_PASSWORD_REJECTED'
    if 'cap_exceeded' in text or 'storage cap' in text:return 'PROVIDER_USAGE_CAP_REACHED'
    if 'accessdenied' in text or 'access denied' in text or 'unauthorized' in text:return 'PROVIDER_ACCESS_DENIED'
    return 'RESTIC_OPERATION_FAILED'

def verification_step(phase,args,env,timeout=1900):
    path='/var/lib/ea-cloud/monitor/offsite-verification-progress.json'
    def record(state,code=None):
        atomic_private(path,json.dumps(dict(observed_at=time.time(),phase=phase,state=state,error_code=code))+'\n')
    record('running');print(json.dumps(dict(phase=phase,state='running')),flush=True)
    process=subprocess.Popen(['/usr/bin/restic','--retry-lock','30s',*args],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try:stdout,stderr=process.communicate(timeout=timeout)
    except (subprocess.TimeoutExpired,KeyboardInterrupt) as error:
        # Let restic release its repository lock on a timeout/interruption.
        os.killpg(process.pid,signal.SIGINT)
        try:process.communicate(timeout=60)
        except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.communicate()
        code='RESTIC_TIMEOUT_REVIEW_PROCESS' if isinstance(error,subprocess.TimeoutExpired) else 'VERIFICATION_INTERRUPTED'
        record('failed',code);raise VerificationFailed(phase+': '+code)
    if process.returncode:
        code=verification_error(stderr.decode(errors='replace'));record('failed',code)
        raise VerificationFailed(phase+': '+code+' (exit '+str(process.returncode)+')')
    record('passed');return stdout

def verify_offsite():
    lock=Path('/var/lib/ea-cloud/monitor/offsite-operation.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    path=Path('/etc/ea-cloud/offsite.env');info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or info.st_mode&0o077:raise ValueError('Private offsite environment required')
    env=dict(os.environ)
    for line in path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith('#'):continue
        name,value=line.split('=',1);parts=shlex.split(value)
        if len(parts)!=1 or not re.fullmatch('[A-Z_][A-Z0-9_]*',name):raise ValueError('Invalid private environment')
        env[name]=parts[0]
    remote_repository(env.get('RESTIC_REPOSITORY',''))
    bundles=list(Path('/var/backups/ea-cloud/engine-state').glob('[0-9]*.tar.gz'))
    if not bundles:raise ValueError('Existing consistent local recovery bundle required')
    bundle=max(bundles,key=lambda p:p.stat().st_mtime_ns)
    if shutil.disk_usage('/var/lib/ea-cloud').free<bundle.stat().st_size*2+256*1024**2:raise ValueError('Restore-check disk headroom required')
    # Never initialize, prune, forget or restore over production paths.
    verification_step('repository_access',['snapshots','--json'],env)
    verification_step('remote_backup',['backup','--json','/var/backups/ea-cloud'],env)
    verification_step('integrity_check',['check'],env)
    target=Path(tempfile.mkdtemp(prefix='offsite-recovery-',dir='/var/lib/ea-cloud/validation'));target.chmod(0o700)
    verification_step('bundle_restore',['restore','latest','--include',str(bundle),'--target',str(target)],env)
    restored=target/str(bundle).lstrip('/')
    with bundle.open('rb') as a,restored.open('rb') as b:
        if hashlib.file_digest(a,'sha256').hexdigest()!=hashlib.file_digest(b,'sha256').hexdigest():raise ValueError('Remote restore checksum mismatch')
    report=dict(observed_at=time.time(),remote_backup_verified=True,repository_check_passed=True,
        consistent_bundle_restore_verified=True,restore_directory=str(target),execution_started=False)
    atomic_private('/var/lib/ea-cloud/monitor/offsite-recovery-verification.json',json.dumps(report,indent=2)+'\n')
    # Record the completed upload for the existing host monitor without requiring
    # a second immediate backup just to refresh its status file. No secrets here.
    status=Path('/var/lib/ea-cloud/monitor/offsite-status.json')
    atomic_private(status,json.dumps(dict(configured=True,offsite_verified=True,
        observed_at=report['observed_at'],reason='Remote backup and consistent recovery bundle verified'))+'\n')
    status.chmod(0o644)
    atomic_private('/var/lib/ea-cloud/monitor/offsite-verification-progress.json',json.dumps(dict(observed_at=time.time(),phase='complete',state='passed',error_code=None))+'\n')
    print(json.dumps(report))

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('mode',choices=['email','offsite','offsite-b2','verify-offsite']);a=parser.parse_args()
    if os.geteuid()!=0 or (a.mode!='verify-offsite' and not os.isatty(0)):raise ValueError('Root and an interactive private terminal required for credentials')
    os.umask(0o077)
    if a.mode=='verify-offsite':return verify_offsite()
    if a.mode=='email':
        sender=input('Authorized Gmail sender address: ').strip()
        if not re.fullmatch(r'[^\s<>@,;]+@[^\s<>@,;]+',sender):raise ValueError('Invalid sender')
        password=getpass.getpass('Gmail app password (hidden, not account password): ').replace(' ','')
        if len(password)!=16 or not password.isascii() or not password.isalnum():raise ValueError('Expected a 16-character Gmail app password')
        secret='/etc/ea-cloud/recovery-keys/alert-smtp.password';atomic_private(secret,password+'\n')
        atomic_private('/etc/ea-cloud/email-alerts.env',environment(dict(EA_ALERT_EMAIL_TO='eacloudhoster@gmail.com',EA_ALERT_SMTP_HOST='smtp.gmail.com',EA_ALERT_SMTP_USER=sender,EA_ALERT_SMTP_PASSWORD_FILE=secret)))
        print('Private SMTP binding saved. No email sent and no timer enabled.')
    else:
        if a.mode=='offsite-b2':
            repository=b2_repository(input('Backblaze bucket S3 endpoint: '),input('Private bucket name: ').strip())
        else:repository=remote_repository(input('Existing/approved restic repository URL: ').strip())
        key=Path('/etc/ea-cloud/recovery-keys/offsite.password')
        if key.exists():
            mode=input('Use the prepared NEW-repository password or supply an EXISTING-repository password? [new/existing]: ').strip()
        else:mode='existing'
        if mode=='existing':
            password=getpass.getpass('Existing restic repository password (hidden): ')
            if not password:raise ValueError('Password required')
            atomic_private(key,password+'\n')
        elif mode!='new':raise ValueError('Choose new or existing explicitly')
        info=key.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or info.st_mode&0o077:raise ValueError('Private root-owned repository key required')
        values=dict(RESTIC_REPOSITORY=repository,RESTIC_PASSWORD_FILE=str(key),RESTIC_CACHE_DIR='/var/cache/ea-cloud-restic')
        if repository.startswith('s3:'):
            values['AWS_ACCESS_KEY_ID']=getpass.getpass('Restricted S3 access key ID (hidden): ')
            values['AWS_SECRET_ACCESS_KEY']=getpass.getpass('Restricted S3 secret access key (hidden): ')
            if not values['AWS_ACCESS_KEY_ID'] or not values['AWS_SECRET_ACCESS_KEY']:raise ValueError('S3 credentials required')
        else:
            values['RESTIC_REST_USERNAME']=input('REST repository username: ').strip()
            values['RESTIC_REST_PASSWORD']=getpass.getpass('REST repository password (hidden): ')
        atomic_private('/etc/ea-cloud/offsite.env',environment(values))
        Path('/var/cache/ea-cloud-restic').mkdir(mode=0o700,parents=True,exist_ok=True)
        print('Private offsite binding saved. No repository initialized, backup sent or retention deletion performed. Escrow the repository encryption password separately before use.')

if __name__=='__main__':
    try:main()
    except VerificationFailed as error:raise SystemExit('OFFSITE_VERIFICATION_FAILED '+str(error))
    except (ValueError,OSError,EOFError,KeyboardInterrupt,subprocess.SubprocessError):raise SystemExit('Configuration incomplete; inspect private files locally. No secret is printed.')
