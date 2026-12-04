#!/usr/bin/env python3
"""Prepare/apply explicit owner-confirmed, account-mode-bound policy. No stop changes, SDK start or orders."""
import argparse,hashlib,hmac,importlib.util,json,os,re,sqlite3,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'vps-mt5-service'))
from demo_worker import DemoAccount,AccountRiskPolicy
from session_authority import private_file
from real_mt5_adapter import assignment_digest
spec=importlib.util.spec_from_file_location('enrollment',Path(__file__).with_name('engine-enrollment.py'));e=importlib.util.module_from_spec(spec);spec.loader.exec_module(e)
def cookie_hash(path,kind):
 text=private_file(path).decode().strip();match=re.search(r'(?:^|;\s*)ea_'+kind+r'_session=([a-f0-9]{64})(?:;|$)',text)
 if not match:raise ValueError('Original session required')
 return hashlib.sha256(match[1].encode()).hexdigest()
def main(demo_only=False):
 p=argparse.ArgumentParser();p.add_argument('--input',required=True,type=Path);p.add_argument('--helper',required=True,type=Path);p.add_argument('--apply',action='store_true');a=p.parse_args()
 if os.geteuid()!=0 or not str(a.helper).startswith('/opt/ea-cloud/releases/'):raise ValueError('Root reviewed helper required')
 v=json.loads(private_file(a.input));alias=v['alias'];source=v['source_alias'];seconds=v['seconds']
 if v.get('owner_confirmed') is not True or not all(re.fullmatch('[a-z][a-z0-9-]{0,47}',s) for s in [alias,source]) or type(seconds) is not int or not 1<=seconds<=3600:raise ValueError('Explicit bounded owner authorization required')
 directory=Path('/etc/ea-cloud/engine-accounts')/alias;master=Path('/etc/ea-cloud/engine-accounts')/source
 cfg=DemoAccount.model_validate_json(private_file(directory/'account.json'));src=DemoAccount.model_validate_json(private_file(master/'account.json'))
 if cfg.account_mode!=v.get('account_mode','demo') or src.account_mode!=v.get('source_account_mode','demo') or (demo_only and (cfg.account_mode!='demo' or src.account_mode!='demo')) or cfg.role!='client' or src.role!='mentor' or cfg.enabled or cfg.execution_approved:raise ValueError('Stopped mode-bound source/follower required')
 if cfg.account_mode=='live' and v.get('live_execution_confirmed') is not True:raise ValueError('Separate explicit live account approval required')
 if subprocess.run(['systemctl','is-active','--quiet','ea-engine-worker@'+alias]).returncode==0:raise ValueError('Stop active SDK session first')
 request=dict(action='prepare-policy',clientSessionHash=cookie_hash(v['client_cookie_file'],'client'),mentorSessionHash=cookie_hash(v['mentor_cookie_file'],'portal'),policy=v['mentor_policy'],apply=False)
 def authorize(apply=False):
  r=subprocess.run(['node',str(a.helper)],input=json.dumps({**request,'apply':apply}).encode(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=30);return json.loads(r.stdout)
 owner=authorize()
 with sqlite3.connect('file:/var/lib/ea-cloud/engine-enrollment/enrollments.sqlite3?mode=ro',uri=True) as db:
  for name,kind,number in [(alias,'client',owner['owner_id']),(source,'mentor',owner['mentor_id'])]:
   row=db.execute('SELECT owner_kind,owner_id,state FROM accounts WHERE alias=?',[name]).fetchone()
   if not row or (row[0],row[1])!=(kind,number) or row[2]!='owned_standby':raise ValueError('Original owner binding mismatch')
 route=hashlib.sha256(json.dumps([owner['mentor_id'],str(src.login),src.server,'*'],separators=(',',':')).encode()).hexdigest();policy=v['mentor_policy'];symbols=v['broker_symbols']
 if not symbols or any(not isinstance(s,str) or not s.strip() or s=='*' for s in symbols):raise ValueError('Exact approved broker symbols required')
 offset=v['quote_clock_offset_seconds']-v['source_quote_clock_offset_seconds']
 if type(offset) not in (int,float) or int(offset)!=offset or abs(offset)>86400:raise ValueError('Approved broker expiration offset required')
 risk=AccountRiskPolicy(pending_expiration_offsets={route:int(offset)},specified_day_as_datetime=v.get('specified_day_as_datetime',False),tenant_id='client:'+str(owner['owner_id']),allowed_sources={route:symbols},symbol_map=v['symbol_map'],max_volume=policy['maxLotSize'],max_exposure_lots=policy['maxExposureLots'],max_open_trades=policy['maxOpenTrades'],max_daily_drawdown=policy['maxDailyDrawdown'],quote_clock_offset_seconds=v['quote_clock_offset_seconds'],**v.get('risk_economics',{}))
 if any(s not in symbols for s in risk.symbol_map.values()):raise ValueError('Mapping outside approved contracts')
 candidate=cfg.model_copy(update={'risk_policy':risk,'enabled':False,'execution_approved':False});gateway=private_file(directory/'gateway-id').decode().strip();now=time.time()
 message=dict(protocol='ea-bot-execution-approval-v1',account_mode=cfg.account_mode,live_execution_confirmed=v.get('live_execution_confirmed') is True,confirmed=True,owner_id=owner['owner_id'],mentor_id=owner['mentor_id'],assignment_digest=assignment_digest(candidate,gateway),issued_at=now,expires_at=now+seconds,max_session_seconds=seconds)
 if v.get('demo_daily_drawdown_waiver') is True:
  if cfg.account_mode!='demo' or src.account_mode!='demo':raise ValueError('Daily drawdown waiver is demo-only')
  message['demo_daily_drawdown_waiver']=True
 # Candidate review is disabled and contains no usable signed approval.
 e.atomic(directory/'bot-execution-policy.candidate.json',candidate.model_dump());e.atomic(directory/'bot-execution-approval.candidate.json',dict(message=message,signed=False))
 if a.apply:
  encrypted=private_file(directory/'mt5-session-verifier-key.cred');key=bytes.fromhex(subprocess.run(['systemd-creds','decrypt','--name=mt5-session-verifier-key','-','-'],input=encrypted,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=5).stdout.decode().strip())
  # Both genuine sessions are checked again in the atomic mentor-policy transaction.
  authorize(True);e.atomic(directory/'account.json',candidate.model_dump());mac=hmac.new(key,b'ea-bot-execution-approval\0'+json.dumps(message,sort_keys=True,separators=(',',':'),allow_nan=False).encode(),hashlib.sha256).hexdigest();e.atomic(directory/'bot-execution-approval.json',dict(message=message,mac=mac))
 print(json.dumps(dict(alias=alias,source_alias=source,applied=a.apply,seconds=seconds,worker_started=False,copier_permit_issued=False,orders_submitted=0,stops_modified=False)))
if __name__=='__main__':
 try:main(demo_only=True)
 except Exception:raise SystemExit('DEMO_POLICY_HELD: verify original owner sessions, exact accounts, policy and reviewed helper') from None
