"""Original-login-bound cloud observer WebRequest permission, never trading."""
import ctypes as C,json,sys,time
from ctypes import wintypes as W

def configure_source(u,k,pid,dialog,kids,button,cls,text,origin):
 if origin!='https://eacloudhoster.online':raise ValueError('Official source capture origin required')
 algo=button('Allow algorithmic trading');dll=button('Allow DLL imports (potentially dangerous, enable only for trusted applications)')
 python=button('Disable algorithmic trading via external Python API');web=button('Allow WebRequest for listed URL:')
 before=[u.SendMessageW(h,0xf0,0,0) for h in (algo,dll,python)]
 if before[0]!=0:raise ValueError('Cloud source must remain read-only')
 lists=[h for h in kids if cls(h)=='SysListView32']
 if len(lists)!=1:raise ValueError('Unique source URL list required')
 view=lists[0];process=k.OpenProcess(0x438,False,pid)
 if not process:raise ValueError('Bound source list unavailable')
 k.VirtualAllocEx.argtypes=[W.HANDLE,C.c_void_p,C.c_size_t,W.DWORD,W.DWORD];k.VirtualAllocEx.restype=C.c_void_p
 k.VirtualFreeEx.argtypes=[W.HANDLE,C.c_void_p,C.c_size_t,W.DWORD]
 k.WriteProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.c_void_p]
 k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.c_void_p]
 class Item(C.Structure):
  _fields_=[('mask',W.UINT),('item',C.c_int),('subitem',C.c_int),('state',W.UINT),('stateMask',W.UINT),('pszText',C.c_void_p),('cchTextMax',C.c_int),('image',C.c_int),('lParam',C.c_ssize_t)]
 remote=k.VirtualAllocEx(process,None,4096,0x3000,4)
 if not remote:k.CloseHandle(process);raise ValueError('Source URL buffer unavailable')
 def entries():
  count=u.SendMessageW(view,0x1004,0,0)
  if not 0<=count<=1000:raise ValueError('Source URL list malformed')
  out=[]
  for index in range(count):
   columns=[]
   for column in (0,1):
    item=Item(mask=1,item=index,subitem=column,pszText=remote+512,cchTextMax=1024)
    if not k.WriteProcessMemory(process,remote,C.byref(item),C.sizeof(item),None):raise ValueError('Source URL list unavailable')
    u.SendMessageW(view,0x1073,index,remote)
    buf=C.create_unicode_buffer(1024)
    if not k.ReadProcessMemory(process,remote+512,C.byref(buf),C.sizeof(buf),None):raise ValueError('Source URL text unavailable')
    columns.append(buf.value.strip().rstrip('/'))
   out.append(next((s for s in columns if s.startswith(('https://','http://'))),next((s for s in columns if s),'')))
  return out
 try:
  if u.SendMessageW(web,0xf0,0,0)!=1:u.SendMessageW(web,0xf5,0,0)
  existing=entries()
  if origin not in existing:
   # Edit the application's own final placeholder. Do not insert synthetic list
   # structures or replace/remove any already trusted URLs.
   index=len(existing)-1
   if index<0 or (existing[index] and 'add' not in existing[index].casefold()):raise ValueError('Source URL placeholder unavailable')
   u.SetForegroundWindow(dialog);u.SetFocus(view)
   edit=u.SendMessageW(view,0x1076,index,0)
   if not edit:
    rect=W.RECT(0,0,0,0)
    k.WriteProcessMemory(process,remote,C.byref(rect),C.sizeof(rect),None)
    if not u.SendMessageW(view,0x100e,index,remote):raise ValueError('Source URL placeholder bounds unavailable')
    k.ReadProcessMemory(process,remote,C.byref(rect),C.sizeof(rect),None)
    point=((rect.top+rect.bottom)//2)<<16 | max(1,rect.left+50)
    for message in (0x201,0x202,0x203,0x202):u.SendMessageW(view,message,1 if message in (0x201,0x203) else 0,point)
    time.sleep(.15)
    edits=[]
    callback=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def visit(h,l):
     if u.IsWindowVisible(h) and cls(h)=='Edit':edits.append(h)
     return True
    u.EnumChildWindows(dialog,callback(visit),0)
    if len(edits)==1:edit=edits[0]
   if not edit:raise ValueError('Source URL edit control unavailable')
   buf=C.create_unicode_buffer(origin);u.SendMessageW(edit,0xc,0,C.addressof(buf))
   entered=C.create_unicode_buffer(1024);u.SendMessageW(edit,0xd,1024,C.addressof(entered))
   if entered.value!=origin:raise ValueError('Source URL editor did not accept the official origin')
   # Losing editor focus commits the URL without triggering the dialog's
   # default OK button before we have verified the entire permission state.
   u.SetFocus(edit);u.keybd_event(0x09,0,0,0);u.keybd_event(0x09,0,2,0);time.sleep(.3)
   # Some terminal builds expose a custom list editor whose model is populated
   # only by OK. Completion still requires a fresh authenticated source heartbeat
   # in the root installer; this UI operation alone is never readiness proof.
  if [u.SendMessageW(h,0xf0,0,0) for h in (algo,dll,python)]!=before:raise ValueError('Trading permission changed unexpectedly')
  u.SendMessageW(button('OK'),0xf5,0,0)
  return dict(source_webrequest_configuration_submitted=True,requires_authenticated_heartbeat=True,origin=origin,algorithmic_trading=False,trading_permissions_unchanged=True,financial_orders=0)
 except Exception:
  try:u.SendMessageW(button('Cancel'),0xf5,0,0)
  except Exception:pass
  raise
 finally:k.VirtualFreeEx(process,remote,0,0x8000);k.CloseHandle(process)

if __name__=='__main__':
 try:
  from pathlib import Path
  sys.path.insert(0,str(Path(__file__).resolve().parent))
  from follower_permissions_ui import apply
  value=json.loads(sys.stdin.read(8193))
  if value.pop('origin',None)!='https://eacloudhoster.online':raise ValueError('Official source origin required')
  print(json.dumps(apply(value,source_origin='https://eacloudhoster.online')))
 except Exception as error:print(json.dumps(dict(source_webrequest_enabled=False,error=str(error),financial_orders=0)));raise SystemExit(1)
