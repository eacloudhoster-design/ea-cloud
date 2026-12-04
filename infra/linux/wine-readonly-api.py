#!/usr/bin/env python3
"""Supervise the private read-only API. Credentials use stdin; liveness never invokes SDK."""
import json,os,subprocess,sys,time,urllib.request,signal
from pathlib import Path

def watch(child,healthy,*,clock=time.monotonic,sleep=time.sleep,startup_seconds=120,interval=10,max_failures=3):
    deadline=clock()+startup_seconds;ready=False;failures=0
    while child.poll() is None:
        if healthy():ready=True;failures=0
        elif ready:
            failures+=1
            if failures>=max_failures:raise RuntimeError('READONLY_LIVENESS_LOST')
        elif clock()>=deadline:raise RuntimeError('READONLY_STARTUP_TIMEOUT')
        sleep(interval)
    # This long-running API must not exit cleanly and silently disable Restart=on-failure.
    return child.returncode or 70

def alive(port,token):
    try:
        req=urllib.request.Request('http://127.0.0.1:'+str(port)+'/livez',headers={'Authorization':'Bearer '+token})
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req,timeout=2) as response:
            data=json.loads(response.read(4097))
        return data.get('protocol')=='EA_READONLY_LIVENESS_V1' and data.get('process_alive') is True and data.get('read_only') is True and data.get('execution_enabled') is False
    except Exception:return False

def api_processes(home,prefix,*,uid=None,proc=Path('/proc')):
    uid=os.getuid() if uid is None else uid;found=[]
    for p in proc.iterdir():
        if not p.name.isdigit():continue
        try:
            if p.stat().st_uid!=uid:continue
            args=(p/'cmdline').read_bytes().split(b'\0')
            env=dict(v.split(b'=',1) for v in (p/'environ').read_bytes().split(b'\0') if b'=' in v)
            if not args[0].lower().endswith(b'python.exe') or not any(b'demo_readonly_api' in a for a in args):continue
            if env.get(b'HOME')!=os.fsencode(home) or env.get(b'WINEPREFIX')!=os.fsencode(prefix):continue
            found.append(int(p.name))
        except (OSError,ValueError):continue
    return found

def clear_owned_apis(home,prefix):
    # Wine may fork Windows Python into its existing terminal wineserver cgroup.
    # Stop only the read-only API for this Unix identity + exact home/prefix;
    # never stop the wineserver, terminal, strategy or an execution worker.
    targets=set(api_processes(home,prefix))
    for pid in targets:
        try:os.kill(pid,signal.SIGTERM)
        except ProcessLookupError:pass
    if targets:time.sleep(1)
    for pid in targets.intersection(api_processes(home,prefix)):
        try:os.kill(pid,signal.SIGKILL)
        except ProcessLookupError:pass


def main():
    child=None;home=None;prefix=None
    try:
        root=Path(os.environ['CREDENTIALS_DIRECTORY']);home=Path(os.environ['HOME'])
        binding=dict(config=json.loads((root/'account.json').read_text()),password=(root/'broker-password').read_text().rstrip('\r\n'),token=(root/'api-token').read_text().strip(),port=int(os.environ['API_PORT']))
        if (binding['config'].get('account_mode') not in ('demo','live','auto') or (binding['config'].get('account_mode')=='live' and binding['config'].get('allow_live_readonly') is not True)) or not 1024<=binding['port']<=65535:raise ValueError('Invalid read-only binding')
        candidate=Path(os.environ['WINEPREFIX'])
        if candidate!=home/'wine':raise ValueError('Account prefix mismatch')
        prefix=candidate
        clear_owned_apis(home,prefix)
        release=Path(__file__).resolve().parents[2]
        module_path='Z:'+str(release/'vps-mt5-service').replace('/','\\')
        entry="import sys,runpy;sys.path.insert(0,"+repr(module_path)+");runpy.run_module('demo_readonly_api',run_name='__main__')"
        child=subprocess.Popen(['/opt/wine-stable/bin/wine',str(home/'python/python.exe'),'-c',entry],stdin=subprocess.PIPE,text=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        child.stdin.write(json.dumps(binding));child.stdin.close()
        return watch(child,lambda:alive(binding['port'],binding['token']))
    except Exception:
        print('Read-only API held or unavailable; restarting without enabling execution',flush=True);return 70
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            try:child.wait(timeout=3)
            except subprocess.TimeoutExpired:child.kill();child.wait(timeout=3)
        if home is not None and prefix is not None:clear_owned_apis(home,prefix)
if __name__=='__main__':
    def stop(signum,frame):raise SystemExit(0)
    signal.signal(signal.SIGTERM,stop)
    sys.exit(main())
