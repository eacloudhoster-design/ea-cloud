#!/usr/bin/env python3
"""Read-only physical-resource admission. Never stops existing account management."""
import json,os,shutil,time
from pathlib import Path
GIB=1024**3

def evaluate(free_bytes,available_bytes,image_bytes,cpu_count,load_one,
             disk_reserve=2*GIB,worker_reserve=GIB,management_reserve=512*1024**2,growth_bytes=0,cpu_idle_fraction=None):
    values=[free_bytes,available_bytes,image_bytes,cpu_count,load_one,disk_reserve,worker_reserve,management_reserve,growth_bytes]
    import math
    if any(not isinstance(v,(int,float)) or not math.isfinite(v) or v<0 for v in values) or cpu_count<1:
        raise ValueError('Invalid resource measurement')
    reasons=[]
    if free_bytes<image_bytes+growth_bytes+disk_reserve:reasons.append('DISK_RESERVE_REQUIRED')
    if available_bytes<worker_reserve+management_reserve:reasons.append('MEMORY_RESERVE_REQUIRED')
    if cpu_idle_fraction is not None and (not isinstance(cpu_idle_fraction,(int,float)) or not math.isfinite(cpu_idle_fraction) or not 0<=cpu_idle_fraction<=1):raise ValueError('Invalid CPU headroom measurement')
    # Load average includes waiting/throttled tasks and lags recovery. Prefer
    # measured physical headroom; count steal and IO-wait as unavailable.
    if (cpu_idle_fraction<0.25 if cpu_idle_fraction is not None else load_one>cpu_count):reasons.append('CPU_CAPACITY_BUSY')
    return dict(admit_new_account=not reasons,reasons=reasons,free_bytes=free_bytes,
        available_bytes=available_bytes,image_bytes=image_bytes,growth_bytes=growth_bytes,required_disk_bytes=image_bytes+growth_bytes+disk_reserve,
        required_memory_bytes=worker_reserve+management_reserve,cpu_count=cpu_count,load_one=load_one,cpu_idle_fraction=cpu_idle_fraction,
        existing_accounts_affected=False,account_count_limit=None,observed_at=time.time())

def measured_cpu_idle(interval=0.5):
    def counters():
        values=[int(v) for v in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]
        if len(values)!=8 or any(v<0 for v in values):raise ValueError('Invalid CPU counters')
        return sum(values),values[3]
    total,idle=counters();time.sleep(interval);after,free=counters();delta=after-total
    if delta<=0 or free<idle:return None
    return (free-idle)/delta

def snapshot(path,image_bytes=0,config=None,growth_bytes=0):
    config=config or {};mem={x.split(':')[0]:int(x.split()[1])*1024 for x in Path('/proc/meminfo').read_text().splitlines()}
    return evaluate(shutil.disk_usage(path).free,mem.get('MemAvailable',0),image_bytes,
        os.cpu_count() or 1,os.getloadavg()[0],
        disk_reserve=max(2*GIB,int(config.get('wine_prefix_reserve_bytes',2*GIB))),
        worker_reserve=max(GIB,int(config.get('worker_memory_reserve_bytes',GIB))),growth_bytes=growth_bytes,cpu_idle_fraction=measured_cpu_idle())

if __name__=='__main__':print(json.dumps(snapshot('/var/lib/ea-cloud'),indent=2))
