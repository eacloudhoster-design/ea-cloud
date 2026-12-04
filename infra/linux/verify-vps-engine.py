#!/usr/bin/env python3
"""Read-only deployed verification. Never sends an execution request."""
import argparse,hashlib,json,subprocess,time,urllib.request,urllib.error
from pathlib import Path

opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def request(url,token=None,body=None):
 headers={'Authorization':'Bearer '+token} if token else {}
 if body is not None:headers['Content-Type']='application/json'
 r=urllib.request.Request(url,headers=headers,data=None if body is None else json.dumps(body).encode())
 try:
  with opener.open(r,timeout=22) as response:return response.status,json.loads(response.read(262145))
 except urllib.error.HTTPError as e:
  try:return e.code,json.loads(e.read(262145))
  except Exception:return e.code,{}

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=Path('/var/lib/ea-cloud/monitor/engine-deployment-verification.json'));args=parser.parse_args()
 report={'observed_at':time.time(),'execution_requests':0,'hosted_app_modified':False}
 root=Path('/etc/ea-cloud');token=(root/'engine-router/router-token').read_text().strip()
 code,data=request('http://127.0.0.1:8004/healthz',token)
 report['execution_gateway']={'http_status':code,**data}
 report['gateway_unauthenticated_rejected']=request('http://127.0.0.1:8004/healthz')[0]==401
 report['gateway_capabilities_closed']=request('http://127.0.0.1:8004/observer/capabilities',token)[0]==503
 relay=(root/'readonly-relay/relay-token').read_text().strip()
 report['relay_health']={'http_status':request('http://127.0.0.1:8005/healthz',relay)[0]}
 report['accounts']=[]
 for row in json.loads((root/'adapter-monitor/accounts.json').read_text())['accounts']:
  start=time.monotonic()
  # Credentials stay exclusively in memory and the pinned loopback request.
  password=(root/'accounts'/row['alias']/'broker-password').read_text().rstrip('\r\n')
  code,data=request('http://127.0.0.1:8005/observer/account-status',relay,dict(login=row['login'],server=row['server'],password=password))
  report['accounts'].append({'alias':row['alias'],'broker':row['broker'],'role':row['role'],'http_status':code,'connected':data.get('connected') is True,'identity_verified':(data.get('login'),data.get('server'),data.get('broker'),data.get('role'))==(row['login'],row['server'],row['broker'],row['role']),'read_only':data.get('read_only') is True,'execution_enabled':data.get('execution_enabled'),'open_positions':data.get('open_positions'),'pending_orders':data.get('pending_orders'),'elapsed_ms':round((time.monotonic()-start)*1000,2)})
 baseline=json.loads(Path('/var/lib/ea-cloud/validation/engine-stop-baseline-20261116.json').read_text())
 report['stops_unchanged']=all((root/'acceptance'/name).is_file() and hashlib.sha256((root/'acceptance'/name).read_bytes()).hexdigest()==value['sha256'] for name,value in baseline.items())
 mirror=json.loads(Path('/run/ea-cloud-execution-gate/state.json').read_text());now=time.time()
 report['stop_publisher_fresh_and_stopped']=mirror['stops_active'] is True and 0<=now-mirror['observed_at']<=3 and now<mirror['expires_at']
 names=['ea-engine-gateway','ea-execution-gates','ea-readonly-account-relay','ea-engine-management','ea-private-provisioner','ea-mt5-status-tunnel']
 report['services']={name:subprocess.run(['systemctl','is-active',name],capture_output=True,text=True).stdout.strip() for name in names}
 report['failed_units']=subprocess.run(['systemctl','list-units','--failed','--no-legend','--no-pager'],capture_output=True,text=True).stdout.strip()
 report['alerts']=json.loads(Path('/var/lib/ea-cloud/monitor/engine-alert-delivery.json').read_text())
 report['all_six_readonly_accounts_healthy']=len(report['accounts'])==6 and all(a['http_status']==200 and a['connected'] and a['identity_verified'] and a['read_only'] and a['execution_enabled'] is False for a in report['accounts'])
 destination=args.output;destination.write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report,indent=2))
 if not all(report[k] for k in ['all_six_readonly_accounts_healthy','stops_unchanged','gateway_unauthenticated_rejected','gateway_capabilities_closed','stop_publisher_fresh_and_stopped']) or report['failed_units'] or any(s!='active' for s in report['services'].values()) or report['execution_gateway']['http_status']!=200 or report['relay_health']['http_status']!=200:raise SystemExit(1)
if __name__=='__main__':main()
