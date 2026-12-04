#!/usr/bin/python3
"""Local infrastructure report. Process liveness is never broker readiness."""
import datetime,json,os,shutil,subprocess,tempfile,time
from pathlib import Path
BROKERS=('deriv','exness','justmarkets','xm','rcg')
def properties(unit):
 r=subprocess.run(['systemctl','show',unit,'-p','ActiveState','-p','SubState','-p','NRestarts','-p','MemoryCurrent','-p','MainPID'],capture_output=True,text=True,timeout=10)
 return dict(line.split('=',1) for line in r.stdout.splitlines() if '=' in line)
def main():
 total,used,free=shutil.disk_usage('/var/lib/ea-cloud')
 memory={}
 for line in Path('/proc/meminfo').read_text().splitlines():
  k,v=line.split(':',1)
  if k in ('MemTotal','MemAvailable','SwapTotal'):memory[k]=int(v.split()[0])*1024
 report={'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'load':os.getloadavg(),'memory_bytes':memory,'disk_bytes':{'total':total,'used':used,'free':free},'brokers':{},'trading_enabled':False,'copy_latency_ms':None,'alerts':[]}
 report['bridge']=properties('ea-readonly-account-relay.service');report['legacy_bridge']=properties('ea-mt5-api.service')
 for key,file in [('mt5_readiness','mt5-readiness.json'),('external_alerts','alert-delivery.json'),('offsite_backup','offsite-status.json')]:
  try:report[key]=json.loads((Path('/var/lib/ea-cloud/monitor')/file).read_text())
  except (OSError,ValueError):report[key]={}
 readiness=report['mt5_readiness']
 if not readiness.get('ready') or time.time()-readiness.get('checked_at',0)>180:report['alerts'].append('Read-only MT5 adapter readiness failed or stale')
 if not readiness.get('broker_connected'):report['alerts'].append('Broker authentication/connectivity unverified')
 try:
  email=json.loads(Path('/var/lib/ea-cloud/monitor/email-alert-delivery.json').read_text())
  if email.get('delivery_verified') and 0<=time.time()-email.get('observed_at',0)<=180:report['external_alerts']=email
 except (OSError,ValueError,TypeError):pass
 if not report['external_alerts'].get('delivery_verified'):report['alerts'].append('External alert delivery not verified')
 if not report['offsite_backup'].get('offsite_verified'):report['alerts'].append('Offsite backup not verified')
 report['simulation']=properties('ea-simulation.service')
 if report['bridge'].get('ActiveState')!='active':report['alerts'].append('Read-only account gateway unavailable')
 fresh=0<=time.time()-readiness.get('checked_at',0)<=180
 for b in BROKERS:
  rows=[a for a in readiness.get('accounts',[]) if a.get('broker')==b]
  accepted=fresh and bool(rows) and all(a.get('healthy') is True for a in rows)
  inventory=[{'alias':a['alias'],'terminal':properties(a['terminal_unit']),'adapter':properties(a['adapter_unit']),'display':properties(a['display_unit']),'role':a['role']} for a in rows]
  report['brokers'][b]={'accounts':inventory,'broker_connection':'VERIFIED_DEMO_READ_ONLY' if accepted else 'UNVERIFIED','account_configured':bool(rows),'execution_ready':False,'read_only':True}
  if rows and not accepted:report['alerts'].append(f'{b}: verified account adapter unavailable or stale')
  for a in inventory:
   if any(a[k].get('ActiveState')!='active' for k in ['terminal','adapter','display']):report['alerts'].append(f'{b}: account process unavailable')
 if free/total<.15:report['alerts'].append('Disk free below 15 percent')
 if memory['MemAvailable']/memory['MemTotal']<.15:report['alerts'].append('Available RAM below 15 percent')
 target=Path('/var/lib/ea-cloud/monitor/status.json')
 fd,tmp=tempfile.mkstemp(dir=target.parent)
 with os.fdopen(fd,'w') as f:json.dump(report,f,indent=2)
 os.replace(tmp,target)
 print(json.dumps({'observed_at':report['observed_at'],'alerts':report['alerts']}))
if __name__=='__main__':main()
