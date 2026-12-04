#!/usr/bin/env python3
"""Consume one original authenticated account enrollment request; read-only only."""
import argparse,fcntl,json,os,subprocess,sys
from pathlib import Path

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--helper',type=Path,required=True);a=p.parse_args()
 if os.geteuid()!=0 or not str(a.helper).startswith('/opt/ea-cloud/releases/') or not a.helper.is_file():raise ValueError('PRIVATE_ENROLLMENT_HOST_REQUIRED')
 lock=Path('/run/ea-provisioning-intent-consumer.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 # Preserve the existing provisioner's closed-stop admission rule: keep queued
 # requests queued during an execution window, rather than failing their claim.
 if os.environ.get('EA_ISOLATED_READONLY_PROVISIONING')!='1' and not all((Path('/etc/ea-cloud/acceptance')/n).is_file() for n in ('XAUUSD.STOP','XAUUSD.CLEANUP_STOP')):return
 r=subprocess.run(['node',str(a.helper)],input=b'{"action":"provision-once"}',stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=450,check=True)
 v=json.loads(r.stdout)
 if not isinstance(v,dict) or type(v.get('processed')) is not bool or v.get('processed') and (v.get('executionEnabled') is not False or v.get('state') not in ('connected','awaiting_verification','review_required')):raise ValueError('ENROLLMENT_RESULT_UNCERTAIN')
 if v['processed']:print(json.dumps(dict(event='readonly_enrollment_transition',state=v['state'],executionEnabled=False)),flush=True)
if __name__=='__main__':
 try:main()
 except Exception:raise SystemExit('READONLY_ENROLLMENT_HELD: preserve original requests, credentials and account state') from None
