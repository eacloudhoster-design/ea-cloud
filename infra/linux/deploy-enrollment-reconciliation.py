#!/usr/bin/env python3
"""Pin the reconciliation consumer and private provisioner on an existing VPS."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile

FILES = (
    'infra/provisioning/dedicated-worker-driver.py',
    'infra/provisioning/private-service.cjs',
    'infra/provisioning/provisioning-intent-consumer.py',
    'infra/provisioning/resource-admission.py',
    'migrations/20261207_provisioning_reconciliation_checks.sql',
)
HELPER = 'artifacts/api-server/dist/lib/bot-session-host.mjs'
CONFIG = Path('/etc/ea-cloud/private-provisioner/config.json')
DATABASE_CONFIG = '/etc/ea-cloud/production-compatibility/active.json'
TIMER = 'ea-provisioning-intent-consumer.timer'
PRIVATE = 'ea-private-provisioner.service'
CONSUMER = 'ea-provisioning-intent-consumer.service'


def atomic_write(path, data, mode):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        scratch = Path(stream.name)
        try:
            os.fchmod(stream.fileno(), mode)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(scratch, path)
        finally:
            scratch.unlink(missing_ok=True)


def systemctl(*args):
    subprocess.run(['systemctl', *args], check=True, stdout=subprocess.DEVNULL)


def private_config(path):
    meta = path.lstat()
    if not stat.S_ISREG(meta.st_mode) or meta.st_uid != 0 or meta.st_mode & 0o077:
        raise ValueError('Expected a root-only regular configuration file')
    return path.read_bytes()


def service_override(command):
    return "[Service]\nExecStart=\nExecStart=" + command + "\n"


def main():
    os.umask(0o077)
    if os.geteuid() != 0:
        raise ValueError('Root access required on the existing provisioning VPS')
    source = Path(__file__).resolve().parents[2]
    def read_git(*args):
        return subprocess.check_output(['git', '-c', f'safe.directory={source}', '-C', str(source), *args])
    commit = read_git('rev-parse', 'HEAD').decode().strip()
    if read_git('status', '--porcelain', '--untracked-files=no'):
        raise ValueError('Use a clean checkout of the reviewed commit')
    release = Path('/opt/ea-cloud/releases') / ('enrollment-reconciliation-' + commit[:12])
    release.mkdir(mode=0o755, exist_ok=True)
    for name in (*FILES, HELPER):
        data = (source / name).read_bytes() if name == HELPER else read_git('show', commit + ':' + name)
        if name == HELPER and b'reconcile-provisioning' not in data:
            raise ValueError('Build the reviewed API helper before rollout')
        target = release / name
        target.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != data:
            raise ValueError('Immutable release differs from the reviewed build')
        if not target.exists():
            atomic_write(target, data, 0o555 if name.endswith('dedicated-worker-driver.py') else 0o444)

    raw = private_config(CONFIG)
    cfg = json.loads(raw)
    driver = release / FILES[0]
    cfg['driver'] = {'path': str(driver), 'sha256': hashlib.sha256(driver.read_bytes()).hexdigest()}
    units = Path('/etc/systemd/system')
    overrides = {
        units / (PRIVATE + '.d/zzzzzzzzzzzzzz-reconciliation.conf'):
            service_override(f'/usr/bin/node {release / FILES[1]}'),
        units / (CONSUMER + '.d/zzzzzzzzzzzzzz-reconciliation.conf'):
            service_override(f'/opt/ea-cloud/infra/linux/.venv/bin/python {release / FILES[2]} --helper {release / HELPER}') + 'TimeoutStartSec=540\n',
    }
    previous = {path: path.read_bytes() if path.exists() else None for path in overrides}
    backup = Path('/var/backups/ea-cloud') / release.name
    backup.mkdir(mode=0o700, parents=True, exist_ok=True)
    for path, data in {CONFIG: raw, **previous}.items():
        snapshot = backup / (path.parent.name + '-' + path.name + '.before')
        if not snapshot.exists():
            atomic_write(snapshot, data if data is not None else b'', 0o600)

    # This migration only adds a timestamp. A short lock timeout prevents a queue stall.
    private_config(Path(DATABASE_CONFIG))
    migrate = """import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
const pg=createRequire(process.cwd()+'/lib/db/package.json')('pg');
const {DATABASE_URL}=JSON.parse(readFileSync(process.argv[1],'utf8'));
const url=new URL(DATABASE_URL);url.searchParams.set('sslmode','verify-full');
const db=new pg.Client({connectionString:url.href,options:'-c lock_timeout=3000 -c statement_timeout=10000'});
try{await db.connect();await db.query(readFileSync(process.argv[2],'utf8'));
const result=await db.query("SELECT pg_get_constraintdef(oid) AS definition FROM pg_constraint WHERE conrelid='mt5_provisioning_audit'::regclass AND conname='mt5_provisioning_audit_event_check'");
if(!result.rows[0]?.definition.includes('no_allocation_confirmed_retry_allowed'))throw Error();
}catch{process.exitCode=1;}finally{await db.end();}"""
    subprocess.run(['node','--input-type=module','-e',migrate,DATABASE_CONFIG,str(release/'migrations/20261207_provisioning_reconciliation_checks.sql')],
                   cwd=source, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   env={k:v for k,v in os.environ.items() if k != 'NODE_TLS_REJECT_UNAUTHORIZED'})

    timer_active = subprocess.run(['systemctl','is-active','--quiet',TIMER]).returncode == 0
    if timer_active:
        systemctl('stop', TIMER)
    try:
        with open('/run/ea-provisioning-intent-consumer.lock', 'a') as lock:
            # An in-flight owner request keeps its original worker and credentials.
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                atomic_write(CONFIG, (json.dumps(cfg)+'\n').encode(), 0o600)
                for path, content in overrides.items():
                    path.parent.mkdir(mode=0o755, exist_ok=True)
                    atomic_write(path, content.encode(), 0o644)
                systemctl('daemon-reload')
                # Verify effective selectors before restarting the provisioner.
                for unit, expected in [(PRIVATE, release / FILES[1]), (CONSUMER, release / HELPER)]:
                    selected = subprocess.check_output(['systemctl','show','-p','ExecStart','--value',unit],text=True)
                    if str(expected) not in selected:
                        raise ValueError('Existing service selector takes precedence')
                systemctl('restart', PRIVATE)
                systemctl('is-active', '--quiet', PRIVATE)
            except Exception:
                atomic_write(CONFIG, raw, 0o600)
                for path, content in previous.items():
                    if content is None:
                        path.unlink(missing_ok=True)
                    else:
                        atomic_write(path, content, 0o644)
                systemctl('daemon-reload')
                systemctl('restart', PRIVATE)
                raise
    finally:
        if timer_active:
            systemctl('start', TIMER)
    print(json.dumps({'release': str(release), 'provisioningTimerResumed': timer_active}))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit('Enrollment deployment held. Check the reviewed release, migration and provisioning service state.') from None
