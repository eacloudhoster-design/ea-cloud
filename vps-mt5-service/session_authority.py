"""Offline operator issuance. Does not connect, trade, clear stops or start workers.

Only an explicit operator command signs a short-lived session. Execution grants
require a reviewed enabled client configuration and an explicit confirmation.
"""
import argparse,json,os,secrets,stat,time,subprocess,hashlib,hmac,sqlite3
from contextlib import closing
from pathlib import Path
from demo_worker import DemoAccount
from private_ipc import sign,verify
from real_mt5_adapter import assignment_digest,verify_session_grant,DemoSessionGrant,state_binding,legacy_binding

CONTROL={'account.json','gateway-id','api-token','mt5-session-verifier-key','mt5-session-authorization'}
def private_file(path):
    path=Path(path)
    # Check every ancestor: no links or writable delegation of authority.
    for parent in [path.parent,*path.parent.parents]:
        m=parent.lstat()
        if stat.S_ISLNK(m.st_mode) or not stat.S_ISDIR(m.st_mode) or m.st_uid!=0 or m.st_mode&0o022:
            raise ValueError('Root protected authority directory required')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:
        m=os.fstat(f.fileno())
        if not stat.S_ISREG(m.st_mode) or m.st_uid!=0 or m.st_mode&0o077 or m.st_size>32768:raise ValueError('Private root file required')
        return f.read(32769)

def make_grant(config,gateway,key,scope,lifetime,now=None,*,demo_daily_drawdown_waiver=False,previous_authorization=None):
    if type(lifetime) is not int or not 1<=lifetime<=3600:raise ValueError('Session lifetime must be 1..3600 seconds')
    now=time.time_ns()//1000000 if now is None else now
    payload=dict(protocol='ea-mt5-session-v1',scope=scope,authorization_id=secrets.token_hex(16),assignment_digest=assignment_digest(config,gateway),issued_ms=now,expires_ms=now+lifetime*1000)
    if previous_authorization is not None:payload['previous_authorization']=previous_authorization.decode()
    if demo_daily_drawdown_waiver:payload['demo_daily_drawdown_waiver']=True
    frame=sign(payload,key)
    verify_session_grant(frame,key,config,gateway,now)
    return frame

def journal_predecessor(root,config,gateway,key):
    witness=Path(config.journal_path+'.real-sdk-binding')
    # Wine paths are converted only for reading the root-protected local ledger.
    if str(witness).startswith('Z:'):witness=Path(str(witness)[2:].replace('\\','/'))
    if not witness.exists():return None
    if witness.is_symlink():raise ValueError('Journal witness must not be redirected')
    binding=witness.read_text()
    if binding==state_binding(config,gateway,key):return None
    journal=Path(config.journal_path)
    if str(journal).startswith('Z:'):journal=Path(str(journal)[2:].replace('\\','/'))
    with closing(sqlite3.connect('file:'+str(journal)+'?mode=ro',uri=True)) as db:
        accepted={row[0]:tuple(row[1:]) for row in db.execute('SELECT id_hash,scope,issued_ms,expires_ms FROM real_sdk_authorizations')}
    candidates=[root/'mt5-session-authorization',*root.glob('issued-*.json'),*root.glob('retired-*')]
    for path in candidates:
        if not path.is_file():continue
        try:
            frame=private_file(path);old=DemoSessionGrant.model_validate(verify(frame,key,'request'))
            consumed=accepted.get(hashlib.sha256(old.authorization_id.encode()).hexdigest())==(old.scope,old.issued_ms,old.expires_ms)
            if consumed and legacy_binding(old.assignment_digest,key)==binding:return frame
        except Exception:continue
    raise ValueError('Signed historical journal authorization required; journal is preserved')


def approved_demo_waiver_seconds(config,gateway,key,owner,frame,requested,now=None):
    now=time.time() if now is None else now;m=frame['message']
    mac=hmac.new(key,b'ea-bot-execution-approval\0'+json.dumps(m,sort_keys=True,separators=(',',':'),allow_nan=False).encode(),hashlib.sha256).hexdigest()
    disabled=config.model_copy(update={'enabled':False,'execution_approved':False})
    if config.account_mode!='demo' or config.role!='client' or owner.get('owner_kind')!='client' or owner.get('mode')!='demo' or m.get('account_mode')!='demo' or m.get('protocol')!='ea-bot-execution-approval-v1' or m.get('confirmed') is not True or m.get('demo_daily_drawdown_waiver') is not True or not hmac.compare_digest(frame['mac'],mac) or m.get('owner_id')!=owner.get('owner_id') or m.get('assignment_digest')!=assignment_digest(disabled,gateway):raise ValueError('Signed original-owner demo waiver required')
    if not m['issued_at']<=now<m['expires_at'] or not 0<m['expires_at']-m['issued_at']<=3600:raise ValueError('Current bounded demo waiver required')
    seconds=min(requested,int(m['expires_at']-now))
    if seconds<1:raise ValueError('Demo waiver expired')
    return seconds

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,required=True)
    parser.add_argument('--scope',choices=['connect-read','connect-execute-demo','connect-execute-live'],required=True)
    parser.add_argument('--seconds',type=int,default=300)
    parser.add_argument('--confirm-user-controlled-execution',action='store_true')
    parser.add_argument('--demo-daily-drawdown-waiver',action='store_true')
    args=parser.parse_args()
    try:
        if os.geteuid()!=0:raise ValueError('Root required')
        if args.scope!='connect-read' and not args.confirm_user_controlled_execution:raise ValueError('Explicit user-controlled execution confirmation required')
        root=args.directory
        config=DemoAccount.model_validate_json(private_file(root/'account.json'))
        gateway=private_file(root/'gateway-id').decode().strip()
        encrypted=root/'mt5-session-verifier-key.cred'
        if encrypted.exists():
            blob=private_file(encrypted)
            keytext=subprocess.run(['/usr/bin/systemd-creds','decrypt','--name=mt5-session-verifier-key','-','-'],input=blob,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=5).stdout.decode().strip()
        else:keytext=private_file(root/'mt5-session-verifier-key').decode().strip()
        key=bytes.fromhex(keytext)
        if args.scope!='connect-read':
            owner=json.loads(private_file(root/'owner-binding.json'))
            if config.risk_policy is None or config.risk_policy.tenant_id!=owner['owner_kind']+':'+str(owner['owner_id']):raise ValueError('Owner policy must match original binding')
        seconds=args.seconds
        if args.demo_daily_drawdown_waiver:
            if args.scope!='connect-execute-demo':raise ValueError('Demo execution scope required')
            owner=json.loads(private_file(root/'owner-binding.json'))
            seconds=approved_demo_waiver_seconds(config,gateway,key,owner,json.loads(private_file(root/'bot-execution-approval.json')),seconds)
        frame=make_grant(config,gateway,key,args.scope,seconds,demo_daily_drawdown_waiver=args.demo_daily_drawdown_waiver,previous_authorization=journal_predecessor(root,config,gateway,key))
        # Do not silently replace a still-active grant or its audit history.
        target=root/'mt5-session-authorization'
        audit=root/('issued-'+secrets.token_hex(16)+'.json')
        for path,data in [(audit,frame)]:
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        temporary=root/('.grant-'+secrets.token_hex(16))
        fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as f:f.write(frame);f.flush();os.fsync(f.fileno())
        os.replace(temporary,target)
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        print(json.dumps({'issued':True,'scope':args.scope,'seconds':seconds,'execution_started':False}))
    except Exception:
        raise SystemExit('Session issuance refused; inspect private configuration and explicit authorization') from None
if __name__=='__main__':main()
