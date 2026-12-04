#!/usr/bin/env python3
"""Read-only local readiness; never signs, clears stops, starts SDK or places orders."""
import argparse,datetime,hashlib,json,os,sqlite3,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'vps-mt5-service'))
from demo_worker import DemoAccount,emergency_stop_active
from session_authority import private_file

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--alias',required=True);a=p.parse_args()
 if os.geteuid()!=0 or not __import__('re').fullmatch('[a-z][a-z0-9-]{0,47}',a.alias):raise ValueError()
 d=Path('/etc/ea-cloud/engine-accounts')/a.alias;c=DemoAccount.model_validate_json(private_file(d/'account.json'))
 with sqlite3.connect('file:/var/lib/ea-cloud/engine-enrollment/enrollments.sqlite3?mode=ro',uri=True) as db:row=db.execute('SELECT owner_kind,owner_id,state FROM accounts WHERE alias=?',[a.alias]).fetchone()
 stop=Path('/etc/ea-cloud/acceptance');latches={n:(stop/n).exists() for n in ['XAUUSD.STOP','XAUUSD.CLEANUP_STOP']};state=lambda unit:subprocess.run(['systemctl','is-active',unit],capture_output=True,text=True).stdout.strip()
 report={'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'alias':a.alias,'account_mode':c.account_mode,'owner_bound':bool(row and row[1] is not None),'enrollment_state':row[2] if row else None,'risk_policy_configured':c.risk_policy is not None,'approval_file_present':((d/'bot-demo-approval.json').is_file() or (d/'bot-execution-approval.json').is_file()),'execution_config_enabled':c.enabled,'execution_approved':c.execution_approved,'worker_state':state('ea-engine-worker@'+a.alias),'standby_state':state('ea-engine-standby@'+a.alias),'copier_state':state('ea-copy-engine'),'emergency_latches':latches,'emergency_gate_closed':emergency_stop_active(),'stop_scope':'global execution, including symbols other than XAUUSD','copier_permit_present':Path('/etc/ea-cloud/copy-engine/authorization.json').is_file(),'orders_submitted':0,'execution_verified':False}
 report['requires_owner_input']=not report['approval_file_present'] or not report['risk_policy_configured'];print(json.dumps(report,indent=2))
if __name__=='__main__':
 try:main()
 except Exception:raise SystemExit('DEMO_PREFLIGHT_UNAVAILABLE: inspect private binding/configuration') from None
