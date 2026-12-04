#!/usr/bin/env python3
"""Optional SMTP outbox; check-only by default. Never prints transport secrets."""
import argparse, hashlib, importlib.util, json, os, smtplib, sqlite3, ssl, stat, time
from email.message import EmailMessage
from pathlib import Path
from operations import queue_alert, atomic_json
_spec=importlib.util.spec_from_file_location('ea_engine_alerts',Path(__file__).with_name('engine-alerts.py'))
_alerts=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(_alerts)
merge_status=_alerts.merge_status

def configuration(env):
    required=['EA_ALERT_SMTP_HOST','EA_ALERT_SMTP_USER','EA_ALERT_SMTP_PASSWORD_FILE','EA_ALERT_EMAIL_TO']
    if any(not env.get(k) for k in required):
        raise ValueError('SMTP host, user, private password file and recipient required')
    cfg={k:env[k].strip() for k in required}
    if any('\r' in v or '\n' in v for v in cfg.values()):raise ValueError('Invalid SMTP configuration')
    if any(c in cfg['EA_ALERT_SMTP_HOST'] for c in '/:@ '):raise ValueError('Invalid SMTP hostname')
    for k in ['EA_ALERT_SMTP_USER','EA_ALERT_EMAIL_TO']:
        if cfg[k].count('@')!=1 or any(c in cfg[k] for c in '<>,; '):raise ValueError('Invalid email address')
    path=Path(cfg['EA_ALERT_SMTP_PASSWORD_FILE']);info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.geteuid() or info.st_mode & 0o077:
        raise ValueError('SMTP password must be an owner-only regular file')
    cfg['password']=path.read_text().strip()
    if not cfg['password']:raise ValueError('SMTP password is empty')
    return cfg

def send_message(cfg,body):
    event=json.loads(body);msg=EmailMessage()
    msg['From']=cfg['EA_ALERT_SMTP_USER'];msg['To']=cfg['EA_ALERT_EMAIL_TO']
    msg['Subject']='EA Cloud infrastructure: '+event['state']
    msg.set_content(json.dumps(event,indent=2))
    with smtplib.SMTP_SSL(cfg['EA_ALERT_SMTP_HOST'],465,timeout=15,context=ssl.create_default_context()) as smtp:
        smtp.login(cfg['EA_ALERT_SMTP_USER'],cfg['password'])
        if smtp.send_message(msg):raise RuntimeError('SMTP recipient rejected')

def deliver(db,cfg,send=send_message):
    sent=0
    rows=db.execute('SELECT id,body,attempts FROM outbox WHERE sent IS NULL AND superseded=0 AND due<=? ORDER BY rowid LIMIT 10',[time.time()]).fetchall()
    for event,body,attempts in rows:
        try:send(cfg,body)
        except Exception:
            with db:db.execute('UPDATE outbox SET attempts=attempts+1,due=? WHERE id=?',[time.time()+min(3600,30*2**min(attempts,7)),event])
        else:
            with db:db.execute('UPDATE outbox SET sent=? WHERE id=?',[time.time(),event])
            sent+=1
    return sent

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--send',action='store_true');a=p.parse_args()
    try:cfg=configuration(os.environ)
    except (ValueError,OSError):
        print(json.dumps(dict(configured=False,delivery_verified=False,reason='Missing or invalid private SMTP configuration')));return 1
    if not a.send:
        print(json.dumps(dict(configured=True,delivery_verified=False,check_only=True)));return 0
    base=Path('/var/lib/ea-cloud/monitor');reports=[]
    for name in ['status.json','engine-status.json']:
        try:reports.append(json.loads((base/name).read_text()))
        except (ValueError,OSError):reports.append({})
    db=sqlite3.connect(base/'email-alert-outbox.sqlite3')
    try:
        queue_alert(db,merge_status(*reports));sent=deliver(db,cfg)
        # Bind delivery proof to this sender, recipient and credential generation.
        fingerprint=hashlib.sha256(json.dumps(cfg,sort_keys=True).encode()).hexdigest()
        db.execute('CREATE TABLE IF NOT EXISTS receipts(config TEXT PRIMARY KEY, confirmations INTEGER)')
        if sent:
            with db:db.execute('INSERT INTO receipts VALUES(?,?) ON CONFLICT(config) DO UPDATE SET confirmations=confirmations+excluded.confirmations',[fingerprint,sent])
        row=db.execute('SELECT confirmations FROM receipts WHERE config=?',[fingerprint]).fetchone()
        pending=db.execute('SELECT count(*) FROM outbox WHERE sent IS NULL AND superseded=0').fetchone()[0]
        atomic_json(base/'email-alert-delivery.json',dict(configured=True,pending=pending,
            confirmed_deliveries=row[0] if row else 0,delivery_verified=bool(row and row[0] and pending==0),observed_at=time.time()))
    finally:db.close()
    return 0

if __name__=='__main__':
    os.umask(0o077);raise SystemExit(main())
