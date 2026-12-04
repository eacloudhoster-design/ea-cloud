#!/usr/bin/env python3
"""Restore only the official URL for an originally owned read-only source.
Uses normal Windows controls; never authorizes execution or loads the broker SDK.
"""
import json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def binding(config,owner,home,now=None):
    now=time.time() if now is None else now
    if config.get('role')!='mentor' or config.get('enabled') is not False or config.get('execution_approved') is not False:raise ValueError('Read-only master binding required')
    if owner.get('owner_kind')!='mentor' or owner.get('role')!='mentor' or type(owner.get('owner_id')) is not int or owner['owner_id']<1:raise ValueError('Original mentor ownership required')
    if any(owner.get(a)!=config.get(b) for a,b in [('login','login'),('server','server'),('broker','broker'),('mode','account_mode')]):raise ValueError('Source identity mismatch')
    verified=owner.get('verified_at')
    if type(verified) not in (int,float) or not 0<=now-verified<86400:raise ValueError('Fresh original source ownership required')
    expected='Z:'+str(home/'terminal/terminal64.exe').replace('/','\\')
    if config.get('terminal_path')!=expected:raise ValueError('Bound source prefix required')
    return dict(origin='https://eacloudhoster.online',terminal_path=expected,login=config['login'])

def main():
    if os.geteuid()==0:raise ValueError('Dedicated source identity required')
    home=Path(os.environ['HOME']);credentials=Path(os.environ['CREDENTIALS_DIRECTORY'])
    if home!=home.resolve() or home.stat().st_uid!=os.geteuid() or Path(os.environ['WINEPREFIX'])!=home/'wine':raise ValueError('Isolated source prefix required')
    packet=binding(json.loads((credentials/'source-account.json').read_text()),json.loads((credentials/'source-owner.json').read_text()),home)
    entry='Z:'+str(ROOT/'vps-mt5-service/source_webrequest_ui.py').replace('/','\\');result=None
    for _ in range(4):
        run=subprocess.run(['/opt/wine-stable/bin/wine',str(home/'python/python.exe'),entry],input=json.dumps(packet),text=True,capture_output=True,timeout=25)
        try:result=json.loads(run.stdout.strip().splitlines()[-1])
        except Exception:result={'source_url_configured':False,'error':'SOURCE_UI_UNAVAILABLE','financial_requests':0}
        if result.get('source_url_configured'):break
        if result.get('error') not in ('Unique bound source terminal required','Source terminal identity mismatch','Source Expert Advisors options unavailable'):break
        time.sleep(2)
    result['observed_at']=time.time();path=home/'source-webrequest-status.json'
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as stream:json.dump(result,stream)
    print('Source observer URL restored; trading permissions unchanged' if result.get('source_url_configured') else 'Source observer URL held; inspect private source status',flush=True)
    return 0 if result.get('source_url_configured') else 1
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as error:print('Source observer permission restoration held: '+(str(error) if type(error) is ValueError else type(error).__name__+(':'+str(error.filename) if getattr(error,'filename',None) and Path(error.filename).name in ('source-account.json','source-owner.json') else ''))+'; no execution enabled',flush=True);sys.exit(1)
