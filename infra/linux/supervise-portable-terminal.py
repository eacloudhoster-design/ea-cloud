#!/usr/bin/env python3
"""Keep a new account unit alive across MT5's child-process live-update handover.
No broker API, orders or credential arguments. Existing units are not changed.
"""
import os,signal,socket,subprocess,time
import json,re
from pathlib import Path

def source_startup(content, value):
 if set(value)!={'protocol','login','server','expert','symbol'} or value['protocol']!='ea-cloud-source-startup-v1':raise ValueError('Invalid source startup binding')
 expert=value['expert']
 if not isinstance(expert,str) or not re.fullmatch(r'EACloudMaster_[a-f0-9]{16}\\[A-Za-z0-9_-]{1,100}',expert):raise ValueError('Owned capture expert required')
 encoding='utf-16' if content.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8'
 text=content.decode(encoding)
 # Original broker credentials remain in the private bootstrap. No replacement
 # login, password, server or account selection is introduced by this overlay.
 pairs=dict((k.casefold(),v.strip()) for k,v in re.findall(r'^([^=\r\n]+)=(.*)$',text,re.M))
 if pairs.get('login')!=str(value['login']) or pairs.get('server')!=value['server']:raise ValueError('Original source login mismatch')
 text=re.sub(r'^\[StartUp\]\s*\n.*?(?=^\[|\Z)','',text,flags=re.M|re.S)
 def experts(match):
  section=match.group(0)
  # Loading a capture EA does not require enabling automated order execution.
  # MT5's global Enabled switch is reflected in terminal_info.trade_allowed.
  for key,setting in [('Enabled','0'),('AllowLiveTrading','0'),('AllowDllImport','0')]:
   section=re.sub(r'^'+key+r'=.*$',key+'='+setting,section,flags=re.M) if re.search(r'^'+key+'=',section,re.M) else section.rstrip()+'\n'+key+'='+setting+'\n'
  return section
 if re.search(r'^\[Experts\]',text,re.M):text=re.sub(r'^\[Experts\]\s*\n.*?(?=^\[|\Z)',experts,text,flags=re.M|re.S)
 else:text+='\n[Experts]\nEnabled=0\nAllowLiveTrading=0\nAllowDllImport=0\n'
 symbol=value['symbol']
 if symbol is not None and (not isinstance(symbol,str) or not symbol or any(ord(c)<32 for c in symbol)):raise ValueError('Verified chart symbol required')
 text+='\n[StartUp]\nExpert='+expert+'\n'+('Symbol='+symbol+'\n' if symbol else '')+'Period=M1\n'
 return text.encode(encoding)

def terminal_running(proc=Path('/proc'),uid=None,own=None,ready=False):
 uid=os.getuid() if uid is None else uid;own=os.getpid() if own is None else own
 for entry in proc.iterdir():
  if not entry.name.isdigit() or int(entry.name)==own:continue
  try:
   if entry.stat().st_uid!=uid:continue
   args=(entry/'cmdline').read_bytes().split(b'\0')
   if any(arg.lower().replace(b'\\',b'/').endswith(b'/terminal64.exe') for arg in args):
    if not ready or (entry/'comm').read_text().strip() in ('main','terminal64.exe'):return True
  except (FileNotFoundError,PermissionError,ProcessLookupError):continue
 return False

def main():
 if os.geteuid()==0:raise RuntimeError('Dedicated account user required')
 home=Path(os.environ['HOME']);terminal=home/'terminal/terminal64.exe'
 if not terminal.is_file() or home.stat().st_uid!=os.getuid():raise RuntimeError('Bound terminal unavailable')
 bootstrap=home/'terminal-bootstrap.ini'
 # Linux reads its own credential mount; Wine's shared namespace need not see it.
 content=(Path(os.environ['CREDENTIALS_DIRECTORY'])/'terminal-login.ini').read_bytes()
 source=Path(os.environ['CREDENTIALS_DIRECTORY'])/'source-startup.json'
 if source.exists():content=source_startup(content,json.loads(source.read_text()))
 fd=os.open(bootstrap,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
 os.fchmod(fd,0o600)
 with os.fdopen(fd,'wb') as stream:stream.write(content)
 win='Z:'+str(bootstrap).replace('/','\\')
 child=subprocess.Popen(['/opt/wine-stable/bin/wine',str(terminal),'/portable','/config:'+win],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 absent=None;notified=False
 while True:
  if not notified and terminal_running(ready=True):
   address=os.environ.get('NOTIFY_SOCKET')
   if address:
    with socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as sock:
     sock.connect('\0'+address[1:] if address.startswith('@') else address);sock.sendall(b'READY=1')
   notified=True
  if child.poll() is None or terminal_running():absent=None
  elif absent is None:absent=time.monotonic()
  elif time.monotonic()-absent>=15:return 1
  time.sleep(1)
if __name__=='__main__':
 try:raise SystemExit(main())
 except Exception:print('Portable terminal supervision failed; details suppressed',flush=True);raise SystemExit(70)
