"""Root-only capture URL configuration in the original account Wine namespace.
Cannot enable algorithmic trading or submit orders. Exact mentor binding required.
"""
import json,os,subprocess,sys,secrets
from pathlib import Path
from demo_worker import DemoAccount
from session_authority import private_file
from terminal_permission_authority import run_bound_ui

def configure(directory,home):
 if os.geteuid()!=0:raise ValueError('ROOT_SOURCE_PERMISSION_AUTHORITY_REQUIRED')
 cfg=DemoAccount.model_validate_json(private_file(directory/'account.json'));owner=json.loads(private_file(directory/'owner-binding.json'))
 if cfg.role!='mentor' or cfg.enabled or cfg.execution_approved or owner.get('owner_kind')!='mentor' or owner.get('role')!='mentor' or (owner.get('login'),owner.get('server'),owner.get('broker'))!=(cfg.login,cfg.server,cfg.broker):raise ValueError('ORIGINAL_READONLY_MENTOR_REQUIRED')
 packet=dict(protocol='ea-follower-permissions-v1',terminal_path=cfg.terminal_path,login=cfg.login,origin='https://eacloudhoster.online')
 return run_bound_ui(directory,home,cfg,packet,'source_permissions_ui.py','source_webrequest_configuration_submitted')

def configure_in_service(directory,home):
 unit='ea-source-permissions-'+directory.name+'-'+secrets.token_hex(4)
 args=['systemd-run','--quiet','--wait','--pipe','--collect','--unit='+unit,'-p','NoNewPrivileges=yes','-p','ProtectSystem=strict','-p','ProtectHome=yes','-p','ReadWritePaths='+str(home)+' /tmp /var/lib/ea-cloud/validation','-p','PrivateTmp=no',sys.executable,str(Path(__file__).resolve()),'--directory',str(directory),'--home',str(home)]
 r=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=80)
 if r.returncode:
  path=Path('/var/lib/ea-cloud/validation/source-permission-service-error.json');fd=os.open(path,os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_NOFOLLOW,0o600)
  with os.fdopen(fd,'w') as f:json.dump(dict(returncode=r.returncode,stdout=r.stdout[-3000:],stderr=r.stderr[-1000:]),f)
  raise ValueError('SOURCE_CAPTURE_URL_PERMISSION_REQUIRED')
 if json.loads(r.stdout.strip().splitlines()[-1]).get('source_webrequest_configuration_submitted') is not True:raise ValueError('SOURCE_CAPTURE_URL_PERMISSION_REQUIRED')
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--directory',type=Path,required=True);p.add_argument('--home',type=Path,required=True);a=p.parse_args()
 try:print(json.dumps(configure(a.directory,a.home)))
 except Exception as error:print(json.dumps(dict(source_webrequest_enabled=False,error=str(error) if type(error) is ValueError else type(error).__name__,financial_orders=0)));raise SystemExit(1)
