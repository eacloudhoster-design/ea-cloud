#!/usr/bin/env python3
"""Read-only candidate boot against original credentials, before switching origin."""
import json,subprocess,sys,time,urllib.request,urllib.error
from pathlib import Path
release=Path(sys.argv[1]).resolve();unit='ea-engine-management-canary'
args=['systemd-run','--quiet','--unit='+unit,'--property=DynamicUser=yes','--property=StateDirectory=ea-cloud-management-canary','--property=WorkingDirectory=/var/lib/ea-cloud-management-canary','--property=PrivateTmp=yes','--property=ProtectSystem=strict','--property=ProtectHome=yes','--property=NoNewPrivileges=yes','--property=MemoryMax=384M','--property=RuntimeMaxSec=90']
for name,path in [('engine-router-token','engine-router/router-token'),('backend.json','production-compatibility/original.json'),('relay-token','readonly-relay/relay-token'),('origin-token','management-api/origin-token'),('provisioner-token','private-provisioner/token')]:args+=['--property=LoadCredential='+name+':/etc/ea-cloud/'+path]
for name,value in dict(NODE_ENV='production',PORT='8007',API_LISTEN_HOST='127.0.0.1',EA_MANAGEMENT_CANARY='1',MT5_VPS_URL='http://127.0.0.1:8005',MT5_ACCOUNT_INVENTORY='1',PUBLIC_WEBSITE_ORIGIN='https://eacloudhoster.online',AUTH_ALLOWED_ORIGINS='https://eacloudhoster.online').items():args+=['--setenv='+name+'='+value]
args+=['/usr/bin/node',str(release/'infra/linux/management-provisioning-launch.mjs')]
def check(path,token=None,method='GET'):
 headers={'x-ea-cloud-origin-token':token} if token else {}
 if method=='POST':headers['content-type']='application/json'
 req=urllib.request.Request('http://127.0.0.1:8007'+path,data=b'{}' if method=='POST' else None,headers=headers,method=method)
 try:
  with urllib.request.urlopen(req,timeout=5) as r:return r.status
 except urllib.error.HTTPError as e:return e.code
try:
 subprocess.run(args,check=True,capture_output=True)
 token=Path('/etc/ea-cloud/management-api/origin-token').read_text().strip()
 for attempt in range(30):
  try:
   if check('/api/healthz',token)==200:break
  except OSError:pass
  time.sleep(.5)
 results={p:check(p,token) for p in ('/api/healthz','/api/readyz','/api/app/mt5-accounts')}
 results['financial_write']=check('/api/signals',token,'POST')
 print(json.dumps({'candidate_http_statuses':results}))
 if results!={'/api/healthz':200,'/api/readyz':200,'/api/app/mt5-accounts':401,'financial_write':403}:raise ValueError('Candidate contract check failed')
 print(json.dumps({'canary':results,'original_data_written':False,'financial_dispatch':False}))
finally:
 subprocess.run(['systemctl','stop',unit],capture_output=True)
 subprocess.run(['systemctl','reset-failed',unit],capture_output=True)
