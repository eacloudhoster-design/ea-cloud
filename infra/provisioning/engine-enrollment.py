#!/opt/ea-cloud/infra/linux/.venv/bin/python
"""Root account enrollment. Standby never imports SDK or enables execution.
Ownership is consumed only from a fresh original-database export, not CLI IDs.
"""
import argparse,fcntl,grp,hashlib,hmac,json,os,pwd,re,secrets,sqlite3,stat,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'vps-mt5-service'))
from demo_worker import DemoAccount

def atomic(path,value,mode=0o600):
    path=Path(path);tmp=path.with_name('.'+path.name+'-'+secrets.token_hex(8))
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    try:
        with os.fdopen(fd,'wb') as f:f.write(value if isinstance(value,bytes) else (json.dumps(value,sort_keys=True)+'\n').encode());f.flush();os.fsync(f.fileno())
        os.replace(tmp,path);fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    finally:
        if tmp.exists():tmp.unlink()

def encrypt(name,value,path):
    result=subprocess.run(['/usr/bin/systemd-creds','encrypt','--name='+name,'-','-'],input=value.encode(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=5)
    atomic(path,result.stdout)

class Enrollments:
    def __init__(self,root=Path('/etc/ea-cloud/engine-accounts'),state=Path('/var/lib/ea-cloud/engine-enrollment'),lock_timeout=0):
        self.root=Path(root);self.state=Path(state)
        for p in (self.root,self.state):
            p.mkdir(mode=0o700,parents=True,exist_ok=True);m=p.lstat()
            if not stat.S_ISDIR(m.st_mode) or p.is_symlink() or m.st_uid!=os.geteuid() or m.st_mode&0o077:raise ValueError('Private enrollment root required')
        self.lease=(self.state/'enrollment.lock').open('a');deadline=time.monotonic()+lock_timeout
        while True:
            try:fcntl.flock(self.lease,fcntl.LOCK_EX|fcntl.LOCK_NB);break
            except BlockingIOError:
                if time.monotonic()>=deadline:self.lease.close();raise
                time.sleep(min(.1,max(0,deadline-time.monotonic())))
        self.db=sqlite3.connect(self.state/'enrollments.sqlite3');self.db.row_factory=sqlite3.Row;self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('CREATE TABLE IF NOT EXISTS accounts(identity TEXT PRIMARY KEY,alias TEXT UNIQUE,broker TEXT,role TEXT,mode TEXT,port INTEGER UNIQUE,owner_kind TEXT,owner_id INTEGER,state TEXT,created_at REAL,updated_at REAL);CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,identity TEXT,event TEXT,observed_at REAL);')
    def close(self):self.db.close();self.lease.close()
    def add_existing(self,alias,config,password,*,home=None,encryptor=encrypt,user_lookup=pwd.getpwnam):
        if not re.fullmatch('[a-z][a-z0-9-]{0,47}',alias):raise ValueError('Invalid alias')
        cfg=DemoAccount.model_validate({k:v for k,v in config.items() if k in DemoAccount.model_fields})
        home=home or Path('/var/lib/ea-cloud/accounts')/alias
        if home.is_symlink() or home.resolve()!=home:raise ValueError('Untrusted account home')
        user=user_lookup('ea-account-'+alias)
        if user.pw_dir!=str(home) or user.pw_uid==0:raise ValueError('Account OS identity mismatch')
        identity=hashlib.sha256(json.dumps([cfg.login,cfg.server],separators=(',',':')).encode()).hexdigest()
        old=self.db.execute('SELECT * FROM accounts WHERE identity=?',[identity]).fetchone()
        if old:
            if (old['alias'],old['broker'],old['role'],old['mode'])!=(alias,cfg.broker,cfg.role,cfg.account_mode):raise ValueError('Enrollment identity conflict')
            if old['state']=='materializing':raise ValueError('Incomplete enrollment requires review')
            return old['port']
        if self.db.execute('SELECT 1 FROM accounts WHERE alias=?',[alias]).fetchone():raise ValueError('Alias already bound')
        import socket
        used={x[0] for x in self.db.execute('SELECT port FROM accounts')};port=None
        for candidate in range(8300,65536):
            if candidate in used:continue
            with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as probe:
                try:probe.bind(('127.0.0.1',candidate));port=candidate;break
                except OSError:continue
        if port is None:raise ValueError('No available OS listener')
        with self.db:
            self.db.execute('INSERT INTO accounts VALUES(?,?,?,?,?,?,NULL,NULL,?,?,?)',[identity,alias,cfg.broker,cfg.role,cfg.account_mode,port,'materializing',time.time(),time.time()])
            self.db.execute('INSERT INTO audit(identity,event,observed_at) VALUES(?,?,?)',[identity,'standby_reserved',time.time()])
        directory=self.root/alias;directory.mkdir(mode=0o700)
        cfg.enabled=False;cfg.execution_approved=False;cfg.risk_policy=None;cfg.expected_sdk_version='5.0.6231'
        cfg.journal_path='Z:'+str(home/'engine-state.sqlite3').replace('/','\\')
        cfg.terminal_path='Z:'+str(home/'terminal/terminal64.exe').replace('/','\\')
        atomic(directory/'account.json',cfg.model_dump());atomic(directory/'gateway-id',(secrets.token_hex(16)+'\n').encode())
        encryptor('broker-password',password,directory/'broker-password.cred')
        encryptor('api-token',secrets.token_hex(32),directory/'api-token.cred')
        encryptor('mt5-session-verifier-key',secrets.token_hex(32),directory/'mt5-session-verifier-key.cred')
        atomic(directory/'runtime.env',('API_PORT='+str(port)+'\n').encode())
        atomic(directory/'host.json',dict(home=str(home),readonly_unit=('ea-selfservice-readonly@'+alias+'.service') if home.parent==Path('/var/lib/ea-cloud/selfservice-accounts') else ('ea-jm-demo-readonly-api.service' if alias=='jm-demo' else 'ea-account-readonly@'+alias+'.service'),terminal_unit=('ea-selfservice-terminal@'+alias+'.service') if home.parent==Path('/var/lib/ea-cloud/selfservice-accounts') else ('ea-jm-demo-terminal.service' if alias=='jm-demo' else 'ea-account-terminal@'+alias+'.service')))
        with self.db:
            self.db.execute("UPDATE accounts SET state='awaiting_owner',updated_at=? WHERE identity=?",[time.time(),identity])
            self.db.execute('INSERT INTO audit(identity,event,observed_at) VALUES(?,?,?)',[identity,'standby_enrolled',time.time()])
        return port
    def bind_verified_owner(self,record):
        required={'login','server','broker','role','mode','owner_kind','owner_id','verified_at','owner_approved'}
        if not required.issubset(record) or record['owner_approved'] is not True or record['owner_kind']!=record['role'] or record['owner_kind'] not in ('mentor','client') or type(record['owner_id']) is not int or record['owner_id']<=0 or not 0<=time.time()-record['verified_at']<=60:raise ValueError('Fresh original ownership evidence required')
        identity=hashlib.sha256(json.dumps([int(record['login']),record['server']],separators=(',',':')).encode()).hexdigest()
        row=self.db.execute('SELECT * FROM accounts WHERE identity=?',[identity]).fetchone()
        if not row or row['state']=='materializing' or (row['broker'],row['role'],row['mode'])!=(record['broker'],record['role'],record['mode']):raise ValueError('Account enrollment not verified')
        if row['owner_kind'] is not None and (row['owner_kind'],row['owner_id'])!=(record['owner_kind'],record['owner_id']):raise ValueError('Owner transfer requires reconciliation')
        atomic(self.root/row['alias']/'owner-binding.json',{k:record[k] for k in ('login','server','broker','role','mode','owner_kind','owner_id','verified_at')})
        with self.db:
            self.db.execute("UPDATE accounts SET owner_kind=?,owner_id=?,state=CASE WHEN state IN ('owned_session','session_stopped','owner_suspended') THEN state ELSE 'owned_standby' END,updated_at=? WHERE identity=?",[record['owner_kind'],record['owner_id'],time.time(),identity])
            self.db.execute('INSERT INTO audit(identity,event,observed_at) VALUES(?,?,?)',[identity,'original_owner_bound_execution_disabled',time.time()])
    def bindings(self,configs):
        rows=self.db.execute("SELECT * FROM accounts WHERE state IN ('awaiting_owner','owned_standby','owned_session','session_stopped','owner_suspended') ORDER BY alias").fetchall();out=[]
        for r in rows:
            cfg=configs(r['alias']);row=dict(login=cfg['login'],server=cfg['server'],broker=r['broker'],role=r['role'],mode=r['mode'],url='http://127.0.0.1:'+str(r['port']),token_credential='engine_'+r['alias'],alias=r['alias'],standby=r['state'] in ('awaiting_owner','owned_standby'),enrollment_state=r['state'])
            if r['owner_kind'] is not None:row.update(owner_kind=r['owner_kind'],owner_id=r['owner_id'])
            out.append(row)
        return out

def publish_runtime():
    if os.geteuid()!=0:raise ValueError('Root routing publisher required')
    target=Path('/run/ea-engine-routing');group=grp.getgrnam('ea-engine-router').gr_gid
    target.mkdir(mode=0o750,exist_ok=True);os.chown(target,0,group);target.chmod(0o750)
    cfg=json.loads(Path('/etc/ea-cloud/engine-router/registry.json').read_text());rows=[]
    for b in cfg['accounts']:
        alias=b['alias']
        if not re.fullmatch('[a-z][a-z0-9-]{0,47}',alias):raise ValueError('Invalid routing alias')
        path=Path('/etc/ea-cloud/engine-accounts')/alias/'api-token.cred';meta=path.lstat()
        if not stat.S_ISREG(meta.st_mode) or meta.st_uid!=0 or meta.st_mode&0o077:raise ValueError('Invalid API credential')
        token=subprocess.run(['/usr/bin/systemd-creds','decrypt','--name=api-token',str(path),'-'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=5).stdout.decode().strip()
        rows.append({**b,'token':token})
    fd=os.open(target,os.O_RDONLY|os.O_DIRECTORY)
    try:
        # atomic() writes mode 0600 first; ownership/mode are set before rename
        # below so a concurrent reader never sees a partially protected token file.
        temporary=target/('.registry-'+secrets.token_hex(8));atomic(temporary,{'accounts':rows})
        os.chown(temporary,0,group);temporary.chmod(0o640);os.replace(temporary,target/'registry.json');os.fsync(fd)
    finally:os.close(fd)


    # The management process receives account origins, never worker API tokens.
    assignments=Path('/run/ea-engine-assignments');api_group=grp.getgrnam('ea-engine-api').gr_gid
    assignments.mkdir(mode=0o750,exist_ok=True);os.chown(assignments,0,api_group);assignments.chmod(0o750)
    temporary=assignments/('.assignments-'+secrets.token_hex(8))
    atomic(temporary,[dict(login=b['login'],server=b['server'],broker=b['broker'],gatewayOrigin='http://127.0.0.1:8004') for b in rows if b['role']=='client'])
    os.chown(temporary,0,api_group);temporary.chmod(0o640);os.replace(temporary,assignments/'assignments.json')

def dynamic_source(record,config_path=Path('/etc/ea-cloud/private-provisioner/worker-driver.json'),host_factory=None):
    from importlib.util import spec_from_file_location,module_from_spec
    spec=spec_from_file_location('worker_driver',ROOT/'infra/provisioning/dedicated-worker-driver.py');module=module_from_spec(spec);spec.loader.exec_module(module)
    meta=config_path.lstat()
    if not stat.S_ISREG(meta.st_mode) or meta.st_uid!=os.geteuid() or meta.st_mode&0o077:raise ValueError('Private provisioner configuration required')
    config=json.loads(config_path.read_text());host=(host_factory or module.SystemdHost)(config)
    account=hashlib.sha256(json.dumps([str(record['login']),record['server']],sort_keys=True,separators=(',',':')).encode()).hexdigest()
    # Enrollment runs under ProtectSystem=strict. It only consumes the allocator;
    # Driver.db() initializes/chmods it and must never be called from this reader.
    allocator=Path(config['state_root'])/'allocations.sqlite3'
    with sqlite3.connect(allocator.absolute().as_uri()+'?mode=ro',uri=True) as db:
        row=db.execute("SELECT request,slot,owner FROM allocations WHERE account=? AND state='verified_readonly'",[account]).fetchone()
        if not row or json.loads(row[2])!=[record['owner_kind'],record['owner_id']]:raise ValueError('Owned provisioned source unavailable')
        slot=next((s for s in config['slots'] if s['id']==row[1]),None)
        if slot is None:
            dynamic=db.execute('SELECT config FROM runtime_slots WHERE id=?',[row[1]]).fetchone()
            if dynamic is None:raise ValueError('Provisioned slot unavailable')
            slot=json.loads(dynamic[0])
    alias=slot['id'];root=Path(config['state_root'])/(alias+'-credentials')
    cfg=json.loads(host.decrypt('account.json',root/'account.json'));password=host.decrypt('broker-password',root/'broker-password')
    if (cfg['login'],cfg['server'],cfg['broker'],cfg['role'],cfg['account_mode'])!=(int(record['login']),record['server'],record['broker'],record['role'],record['mode']):raise ValueError('Provisioned identity mismatch')
    home=Path(slot['home'])
    if home!=Path('/var/lib/ea-cloud/selfservice-accounts')/alias:raise ValueError('Unexpected provisioned home')
    return alias,cfg,password,home

def needs_standby_process(binding):
    return binding.get('standby') is True and binding.get('owner_kind') in ('client','mentor') and type(binding.get('owner_id')) is int and binding['owner_id']>0


def dynamic_worker_fragment(template):
    # Requires/After dependencies cannot be removed with an empty drop-in.
    # Render a complete instance fragment; template service drop-ins still apply.
    replacements={'ea-account-display@%i.service':'ea-selfservice-display@%i.service','ea-account-terminal@%i.service':'ea-selfservice-terminal@%i.service','ea-account-readonly@%i.service':'ea-selfservice-readonly@%i.service'}
    if not template.startswith('[Unit]') or '[Service]' not in template:raise ValueError('Reviewed worker template required')
    for original,target in replacements.items():template=template.replace(original,target)
    return '# Generated EA Cloud dynamic worker binding; shared template overrides apply.\n'+template

def configure_dynamic_units(alias,home,unit_root=Path('/etc/systemd/system')):
    if not re.fullmatch('ss-[a-z0-9]{1,20}',alias) or home!=Path('/var/lib/ea-cloud/selfservice-accounts')/alias:raise ValueError('Invalid dynamic account binding')
    changed=False
    def publish(path,text):
        nonlocal changed
        if os.path.lexists(path):
            meta=path.lstat()
            if not stat.S_ISREG(meta.st_mode) or meta.st_uid!=0 or meta.st_mode&0o022:raise ValueError('Protected generated unit required')
            if path.read_text()==text:return
        atomic(path,text.encode(),0o644);changed=True
    template=unit_root/'ea-engine-worker@.service';meta=template.lstat()
    if not stat.S_ISREG(meta.st_mode) or meta.st_uid!=0 or meta.st_mode&0o022:raise ValueError('Protected worker template required')
    instance=unit_root/('ea-engine-worker@'+alias+'.service')
    if os.path.lexists(instance):
        meta=instance.lstat()
        if not stat.S_ISREG(meta.st_mode) or meta.st_uid!=0 or meta.st_mode&0o022 or not instance.read_text().startswith('# Generated EA Cloud dynamic worker binding;'):raise ValueError('Existing custom worker fragment requires review')
    publish(instance,dynamic_worker_fragment(template.read_text()))
    for mode in ('standby','worker'):
        path=unit_root/('ea-engine-'+mode+'@'+alias+'.service.d/20-dynamic-host.conf');path.parent.mkdir(exist_ok=True)
        text='[Service]\nEnvironmentFile=\nEnvironmentFile=/var/lib/ea-cloud/private-provisioner/'+alias+'-runtime.env\nEnvironmentFile=/etc/ea-cloud/engine-accounts/'+alias+'/runtime.env\nReadWritePaths=\nReadWritePaths='+str(home)+' /tmp\n'
        publish(path,text)
    return changed

def configure_source_permission(alias,account_root,systemd_root=Path('/etc/systemd/system')):
    # Called only after fresh original-owner binding. No execution approval is created.
    if not re.fullmatch('ss-[a-z0-9]{1,20}',alias):return False
    root=account_root/alias;owner=json.loads((root/'owner-binding.json').read_text());cfg=json.loads((root/'account.json').read_text())
    if owner.get('owner_kind')!='mentor' or owner.get('role')!='mentor' or cfg.get('role')!='mentor':return False
    if cfg.get('enabled') is not False or cfg.get('execution_approved') is not False:raise ValueError('Read-only source configuration required')
    helper=ROOT/'infra/linux/source-webrequest-restore.py'
    template=systemd_root/'ea-source-observer-url@.service'
    service='[Unit]\nDescription=EA Cloud owned read-only source network recovery %i\nAfter=ea-selfservice-terminal@%i.service\nPartOf=ea-selfservice-terminal@%i.service\nStartLimitIntervalSec=300\nStartLimitBurst=3\n[Service]\nType=oneshot\nRemainAfterExit=yes\nUser=ea-account-%i\nGroup=ea-account-%i\nEnvironmentFile=/var/lib/ea-cloud/private-provisioner/%i-runtime.env\nLoadCredential=source-account.json:'+str(account_root)+'/%i/account.json\nLoadCredential=source-owner.json:'+str(account_root)+'/%i/owner-binding.json\nExecStart=/opt/ea-cloud/infra/linux/.venv/bin/python '+str(helper)+'\nExecReload=/opt/ea-cloud/infra/linux/.venv/bin/python '+str(helper)+'\nRestart=on-failure\nRestartSec=30\nTimeoutStartSec=110\nNoNewPrivileges=yes\nProtectHome=yes\nProtectSystem=strict\nReadWritePaths=/var/lib/ea-cloud/selfservice-accounts/%i /tmp\nUMask=0077\nMemoryMax=128M\nTasksMax=60\n'
    path=systemd_root/('ea-selfservice-terminal@'+alias+'.service.d/60-source-observer-url.conf')
    text='[Unit]\nWants=ea-source-observer-url@'+alias+'.service\n'
    changed=False
    for target,content in [(template,service),(path,text)]:
        if target.exists() and target.read_text()==content:continue
        target.parent.mkdir(parents=True,exist_ok=True);atomic(target,content.encode(),0o644);changed=True
    return changed


def reconcile_revocations(enroll,approved_owners,stop,before_stop=lambda:None):
    rows=enroll.db.execute("SELECT * FROM accounts WHERE state IN ('owned_session','owned_standby','owner_suspended')").fetchall()
    def matches(row):
        owner=approved_owners.get(row['identity'])
        return owner is not None and owner[:2]==(row['owner_kind'],row['owner_id']) and owner[3]==row['role'] and owner[2] in (None,row['broker']) and owner[4] in (None,row['mode'])
    revoked=[r for r in rows if r['state']=='owner_suspended' or not matches(r)]
    if not revoked:return []
    with enroll.db:
        for row in revoked:
            enroll.db.execute("UPDATE accounts SET state='owner_suspended',updated_at=? WHERE identity=?",[time.time(),row['identity']])
            if row['state']!='owner_suspended':enroll.db.execute('INSERT INTO audit(identity,event,observed_at) VALUES(?,?,?)',[row['identity'],'owner_revoked_routing_denied',time.time()])
    try:before_stop()
    finally:
        for row in revoked:
            try:stop(row['alias']);event='owner_revoked_worker_stopped_no_orders_closed'
            except Exception:event='owner_revoked_worker_shutdown_uncertain'
            with enroll.db:enroll.db.execute('INSERT INTO audit(identity,event,observed_at) VALUES(?,?,?)',[row['identity'],event,time.time()])
    return [r['alias'] for r in revoked]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--enroll-existing-standby',action='store_true');p.add_argument('--consume-owned-inventory',action='store_true');p.add_argument('--publish-runtime-only',action='store_true');args=p.parse_args()
    if os.geteuid()!=0:raise SystemExit('Root enrollment required')
    os.umask(0o077)
    if args.publish_runtime_only:publish_runtime();return
    snapshot=None
    if args.consume_owned_inventory:
        # Broker/network verification must not hold the mutation lease needed
        # by an owner's Start/Stop command. Recheck snapshot freshness below.
        cursor_path=Path('/var/lib/ea-cloud/engine-enrollment/verification-cursor.json')
        cursor=json.loads(cursor_path.read_text()).get('next_cursor',0) if cursor_path.exists() else 0
        result=subprocess.run(['/usr/bin/node',str(ROOT/'infra/provisioning/export-engine-bindings.cjs'),'--snapshot',str(cursor)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=50)
        snapshot=json.loads(result.stdout)
    enroll=Enrollments()
    try:
        if args.enroll_existing_standby:
            monitor=json.loads(Path('/etc/ea-cloud/adapter-monitor/accounts.json').read_text())
            for row in monitor['accounts']:
                alias=row['alias'];root=Path('/etc/ea-cloud/accounts')/alias;cfg=json.loads((root/'account.json').read_text());cfg['role']=row['role']
                enroll.add_existing(alias,cfg,(root/'broker-password').read_text().rstrip('\r\n'))
        if args.consume_owned_inventory:
            cursor_path=enroll.state/'verification-cursor.json'
            if snapshot.get('protocol')!='ea-original-owner-snapshot-v2' or not 0<=time.time()-snapshot['observed_at']<=60:raise ValueError('Fresh original ownership snapshot required')
            records=snapshot['verified']
            approved_owners={r['identity']:(r['owner_kind'],r['owner_id'],r['broker'],r['role'],r['mode']) for r in snapshot['approved']}
            atomic(cursor_path,{'next_cursor':snapshot['next_cursor']})
            enrollment_held=0;dynamic_units_changed=False;source_units_changed=[]
            for record in records:
                identity=hashlib.sha256(json.dumps([int(record['login']),record['server']],separators=(',',':')).encode()).hexdigest()
                try:
                    if not enroll.db.execute('SELECT 1 FROM accounts WHERE identity=?',[identity]).fetchone():
                        alias,cfg,password,home=dynamic_source(record)
                        enroll.add_existing(alias,cfg,password,home=home)
                    enroll.bind_verified_owner(record)
                    row=enroll.db.execute('SELECT alias FROM accounts WHERE identity=?',[identity]).fetchone()
                    if row and row['alias'].startswith('ss-'):
                        home=Path(json.loads((enroll.root/row['alias']/'host.json').read_text())['home'])
                        dynamic_units_changed=configure_dynamic_units(row['alias'],home) or dynamic_units_changed
                    if row and configure_source_permission(row['alias'],enroll.root):dynamic_units_changed=True;source_units_changed.append(row['alias'])
                except Exception:
                    enrollment_held+=1
                    with enroll.db:enroll.db.execute('INSERT INTO audit(identity,event,observed_at) VALUES(?,?,?)',[identity,'enrollment_verification_held',time.time()])
            def deny_revoked_routes():
                atomic(Path('/etc/ea-cloud/engine-router/registry.json'),{'accounts':enroll.bindings(lambda alias:json.loads((enroll.root/alias/'account.json').read_text()))})
                publish_runtime()
            reconcile_revocations(enroll,approved_owners,lambda alias:subprocess.run(['systemctl','stop','ea-engine-worker@'+alias+'.service'],check=True),deny_revoked_routes)
            if dynamic_units_changed:subprocess.run(['systemctl','daemon-reload'],check=True)
            for alias in source_units_changed:subprocess.run(['systemctl','--no-block','start','ea-source-observer-url@'+alias+'.service'],check=True)
        registry=Path('/etc/ea-cloud/engine-router/registry.json')
        bindings=enroll.bindings(lambda alias:json.loads((enroll.root/alias/'account.json').read_text()))
        # Publish all bindings atomically; existing workers retain their processes.
        prior=json.loads(registry.read_text())
        atomic(registry,{'accounts':bindings})
        changed=prior.get('accounts')!=bindings
        publish_runtime()
        if args.consume_owned_inventory:
            for b in bindings:
                if needs_standby_process(b):subprocess.run(['systemctl','enable','--now','ea-engine-standby@'+b['alias']+'.service'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        print(json.dumps({'accounts':len(bindings),'owned':sum('owner_kind' in b for b in bindings),'execution_enabled':False,'gateway_reloaded':changed,**({'proof_unavailable':len(snapshot['unavailable']),'enrollment_held':enrollment_held,'next_verification_cursor':snapshot['next_cursor']} if args.consume_owned_inventory else {})}))
    finally:enroll.close()
if __name__=='__main__':
    try:main()
    except Exception:raise SystemExit('ENGINE_ENROLLMENT_HELD: inspect private ownership/runtime evidence') from None
