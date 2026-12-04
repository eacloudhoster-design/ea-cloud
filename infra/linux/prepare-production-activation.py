#!/usr/bin/env python3
"""Prepare reviewable activation files only. Never enables units, signs grants or clears stops."""
import argparse,json,os,time
from pathlib import Path

def profile(live=False):
 return {'EA_BOT_EXECUTION_ENABLED':'1','EA_BOT_LIVE_EXECUTION_ENABLED':'1' if live else '0','EA_BOT_AUTHORIZATION_MODE':'authenticated','EA_AUTOMATIC_LICENSE_ROUTING':'1','EA_SCANNER_EXECUTION_QUEUE':'1'}

def prepare(target):
 if os.geteuid()!=0 or target!=Path('/var/lib/ea-cloud/production-activation'):raise ValueError('Fixed root-controlled candidate directory required')
 target.mkdir(mode=0o700,parents=True,exist_ok=True)
 for mode,live in [('demo',False),('demo-and-live',True)]:
  env=profile(live);text='[Service]\n'+''.join('Environment='+k+'='+v+'\n' for k,v in env.items())+'UnsetEnvironment=EA_BOT_AUTHORIZATION_DEADLINE\n'
  p=target/(mode+'.candidate.conf');fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
  with os.fdopen(fd,'w') as f:f.write(text)
 report={'prepared_at':time.time(),'applied':False,'financial_orders':0,'stops_cleared':False,'render_required':{'EA_MT5_MANAGEMENT_ONLY':'0','EA_BOT_LIVE_EXECUTION_ENABLED':'must match approved demo/live profile'},'required_owner_decisions':['Hardware capacity/downtime approval','Production scope: authenticated demo only or authenticated demo and live accounts under existing owner/licence/risk checks','Confirm which operator-maintenance stops may be retired after all real stop causes are resolved'],'preserved_controls':['Original ownership and licence','Client risk and broker constraints','Emergency stop and ownership fencing','Durable journal and duplicate prevention'],'no_product_test_caps':True,'native_lease_seconds':3600,'native_lease_automatically_renewed':True,'customer_records_modified':False};p=target/'PREPARATION.json';p.write_text(json.dumps(report,indent=2)+'\n');p.chmod(0o600);return report
if __name__=='__main__':print(json.dumps(prepare(Path('/var/lib/ea-cloud/production-activation')),indent=2))
