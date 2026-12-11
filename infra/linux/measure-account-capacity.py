#!/usr/bin/env python3
"""Read-only actual per-terminal PSS, swap, disk and process footprint; no orders."""
import json,subprocess,time,os,sqlite3
from pathlib import Path
if os.geteuid()!=0:raise SystemExit('ROOT_READ_ONLY_CAPACITY_AUDIT_REQUIRED')
registry=json.loads(Path('/etc/ea-cloud/engine-router/registry.json').read_text())['accounts'];rows=[];seen=set()
for binding in registry:
 alias=binding['alias'];host=json.loads((Path('/etc/ea-cloud/engine-accounts')/alias/'host.json').read_text());home=Path(host['home']);pids=set();units=[]
 for unit in ['ea-account-display@'+alias,'ea-account-terminal@'+alias,'ea-account-readonly@'+alias,'ea-selfservice-display@'+alias,'ea-selfservice-terminal@'+alias,'ea-selfservice-readonly@'+alias,'ea-engine-worker@'+alias,'ea-engine-standby@'+alias]:
  r=subprocess.run(['systemctl','show',unit,'-p','ActiveState','-p','ControlGroup','-p','MemoryCurrent'],capture_output=True,text=True);v=dict(s.split('=',1) for s in r.stdout.splitlines() if '=' in s)
  if v.get('ActiveState')!='active':continue
  units.append(unit);group=v.get('ControlGroup')
  if not group:continue
  cgroup=Path('/sys/fs/cgroup')/group.lstrip('/')
  for file in [cgroup/'cgroup.procs',*cgroup.glob('*/cgroup.procs')]:
   try:pids.update(int(p) for p in file.read_text().split())
   except OSError:pass
 if not any('terminal@' in u or 'engine-worker@' in u for u in units):continue
 pss=0;swap_pss=0;errors=0
 for pid in pids-seen:
  try:
   mapping=dict(line.split(':',1) for line in (Path('/proc')/str(pid)/'smaps_rollup').read_text().splitlines() if ':' in line);pss+=int(mapping['Pss'].split()[0])*1024;swap_pss+=int(mapping.get('SwapPss','0').split()[0])*1024
  except (OSError,StopIteration):errors+=1
 seen|=pids
 allocated=int(subprocess.check_output(['du','-s','-B1',str(home)],text=True).split()[0])
 rows.append({'alias':alias,'broker':binding['broker'],'role':binding['role'],'owner_kind':binding.get('owner_kind'),'resident_pss_bytes':pss,'swapped_pss_bytes':swap_pss,'resident_plus_swap_pss_bytes':pss+swap_pss,'allocated_disk_bytes':allocated,'active_units':units,'processes':len(pids),'process_measurement_errors':errors})
mem={s.split(':',1)[0]:int(s.split()[1])*1024 for s in Path('/proc/meminfo').read_text().splitlines()};st=os.statvfs('/')
r={'observed_at':time.time(),'physical_cpus':os.cpu_count(),'total_ram_bytes':mem['MemTotal'],'available_ram_bytes':mem['MemAvailable'],'swap_used_bytes':mem['SwapTotal']-mem['SwapFree'],'free_disk_bytes':st.f_bavail*st.f_frsize,'active_terminal_accounts':len(rows),'accounts':rows,'financial_orders':0,'capacity_note':'Observed footprints are not a guarantee for all account workloads; admission reserves remain authoritative.'}
p=Path('/var/lib/ea-cloud/validation/CORE_ACCOUNT_CAPACITY_20261211.json');p.write_text(json.dumps(r,indent=2));p.chmod(0o600);print(json.dumps({**{k:v for k,v in r.items() if k!='accounts'},'per_account':[{'broker':a['broker'],'role':a['role'],'pss_mib':round(a['resident_pss_bytes']/1024**2,1),'swap_pss_mib':round(a['swapped_pss_bytes']/1024**2,1),'combined_pss_mib':round(a['resident_plus_swap_pss_bytes']/1024**2,1),'disk_gib':round(a['allocated_disk_bytes']/1024**3,2)} for a in rows]},indent=2))
