#!/usr/bin/env python3
"""Read-only acceptance snapshots after copier receipts, with a bounded fallback.
Never enables execution, changes grants, clears stops, or submits orders.
"""
import argparse,json,os,pathlib,select,subprocess,time
RECEIPT='[CopyEngine] observer receipt timing; broker fill requires broker evidence'
def receipt_line(raw):
 try:
  row=json.loads(raw);message=row.get('MESSAGE','');event=json.loads(message)
  return event.get('msg')==RECEIPT
 except (ValueError,TypeError,AttributeError):return False

def monitor(approval,observer,*,fallback_seconds=20):
 frame=json.loads(approval.read_text())['message'];now=time.time();expiry=frame['expires_at']
 if frame.get('confirmed') is not True or not frame['issued_at']<=now<expiry or expiry-frame['issued_at']>3600:raise ValueError('Unexpired bounded approval required for acceptance observation')
 child=subprocess.Popen(['journalctl','-u','ea-copy-engine.service','--follow','--since=now','-o','json','--no-pager'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
 last=None;next_snapshot=0;last_snapshot=-float('inf');pending=False
 try:
  while time.time()<expiry:
   ready=select.select([child.stdout],[],[],min(1,max(0,expiry-time.time())))[0]
   if ready:
    line=child.stdout.readline()
    if not line:raise ValueError('Copier journal observation unavailable')
    pending=receipt_line(line) or pending
   if ((pending and time.monotonic()-last_snapshot>=3) or time.monotonic()>=next_snapshot) and time.time()<expiry:
    result=subprocess.run(['/usr/bin/python3',str(observer)],capture_output=True,text=True,timeout=min(35,max(1,expiry-time.time())))
    if result.returncode:print(json.dumps({'monitor_error':'Read-only snapshot unavailable','at':time.time()}),flush=True)
    else:
     data=json.loads(result.stdout);summary={k:data.get(k) for k in ('follower_positions','follower_deals','broker_confirmed_latency')};summary['source_events']=[e for e in data.get('source_events',[]) if e.get('receivedAt','')>=time.strftime('%Y-%m-%dT%H:%M:%S',time.gmtime(frame['issued_at']))]
     key=json.dumps(summary,sort_keys=True)
     if key!=last:print(json.dumps({'at':data.get('observed_at'),**summary}),flush=True);last=key
    pending=False;last_snapshot=time.monotonic();next_snapshot=last_snapshot+fallback_seconds
 finally:
  child.terminate()
  try:child.wait(timeout=3)
  except subprocess.TimeoutExpired:child.kill();child.wait()
 print('AUTHORIZED_WINDOW_EXPIRED',flush=True)

def main():
 p=argparse.ArgumentParser();p.add_argument('--approval',type=pathlib.Path,required=True);p.add_argument('--observer',type=pathlib.Path,required=True);a=p.parse_args()
 if os.geteuid()!=0 or a.approval.is_symlink() or a.observer.is_symlink() or not a.observer.is_file():raise ValueError('Private root operator paths required')
 monitor(a.approval,a.observer)
if __name__=='__main__':main()
