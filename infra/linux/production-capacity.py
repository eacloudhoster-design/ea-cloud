#!/usr/bin/env python3
"""Read-only planning estimates, never account quotas, execution or purchasing."""
import argparse,json,os,shutil,time
from pathlib import Path
GIB=1024**3

def estimate(ram_gib,accounts,current_accounts=7,preserved_gib=56,base_gib=2,per_account_gib=1,reserve=.25):
 if ram_gib<=0 or accounts<0 or not 0<reserve<1:raise ValueError('Positive hardware and valid reserve required')
 return {'ram_gib':ram_gib,'planning_account_envelope':max(0,int((ram_gib*(1-reserve)-base_gib)//per_account_gib)),
  'target_accounts':accounts,'required_ram_gib':round((base_gib+accounts*per_account_gib)/(1-reserve),2),
  'required_disk_gib':round((preserved_gib+max(0,accounts-current_accounts)*3+10)/(1-reserve),2),
  'not_a_software_limit':True,'broker_throughput_certified':False}

def report(accounts):
 disk=shutil.disk_usage('/');memory={line.split(':')[0]:int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines() if line.split(':')[0] in ['MemTotal','MemAvailable','SwapTotal','SwapFree']}
 return {'observed_at':time.time(),'cpu_count':os.cpu_count(),'disk':{'total':disk.total,'used':disk.used,'free':disk.free},'memory':memory,
 'observations':{'dedicated_account_homes_gib':[2.19,1.94,1.96,2.87,1.96,1.96,1.96],'last_follower_terminal_peak_bytes':644222976,'last_sdk_worker_peak_bytes':182894592},
 'assumptions':{'control_plane_base_gib':2,'budget_per_connected_account_gib':1,'headroom_fraction':.25,'additional_account_disk_gib':3,'log_and_staging_disk_gib':10,'existing_accounts':7,'include_each_master_and_follower':True},
 'scenarios':[estimate(n,accounts,preserved_gib=disk.used/GIB) for n in [8,16,32]],'execution_changed':False}
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--accounts',type=int,default=10);a=p.parse_args();print(json.dumps(report(a.accounts),indent=2))
