"""Bound follower permissions only; caller must validate an unexpired execution grant."""
import json,sys,time,re

def validate(value):
    if set(value)!={'protocol','terminal_path','login'} or value['protocol'] not in ('ea-follower-permissions-v1','ea-follower-permissions-revoke-v1') or type(value['login']) is not int or value['login']<1:raise ValueError('Invalid follower binding')
    if not isinstance(value['terminal_path'],str) or not value['terminal_path'].lower().endswith('\\terminal64.exe'):raise ValueError('Invalid terminal path')
    return value

def wait_for_bound_window(probe,sleep=time.sleep,attempts=180):
    for _ in range(attempts):
        result=probe()
        if result is not None:return result
        sleep(.25)
    raise ValueError('Bound follower login window not ready before deadline')

def apply(value,source_origin=None):
    if source_origin is not None and value.get('protocol')!='ea-follower-permissions-v1':raise ValueError('Invalid source permission operation')
    import ctypes as C
    from ctypes import wintypes as W
    value=validate(value);u=C.WinDLL('user32',use_last_error=True);k=C.WinDLL('kernel32',use_last_error=True)
    u.SendMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM];u.SendMessageW.restype=C.c_ssize_t
    u.GetWindowTextW.argtypes=[W.HWND,W.LPWSTR,C.c_int];u.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
    callback=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def text(h):
        b=C.create_unicode_buffer(1024);u.GetWindowTextW(h,b,len(b));return b.value
    def cls(h):
        b=C.create_unicode_buffer(256);u.GetClassNameW(h,b,len(b));return b.value
    def windows(parent=None):
        out=[]
        def visit(h,l):
            if parent is None or u.IsWindowVisible(h):out.append(h)
            return True
        if parent is None:u.EnumWindows(callback(visit),0)
        else:u.EnumChildWindows(parent,callback(visit),0)
        return out
    k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
    k.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]
    k.CloseHandle.argtypes=[W.HANDLE]
    def bound_window():
        mains=[h for h in windows() if cls(h)=='MetaQuotes::MetaTrader::5.00']
        if len(mains)>1:raise ValueError('Unique bound follower terminal required')
        if not mains:return None
        main=mains[0];pid=W.DWORD();u.GetWindowThreadProcessId(main,C.byref(pid))
        process=k.OpenProcess(0x1000,False,pid.value)
        if not process:return None
        image=C.create_unicode_buffer(2048);length=W.DWORD(len(image))
        if not k.QueryFullProcessImageNameW(process,0,image,C.byref(length)) or image.value.casefold()!=value['terminal_path'].casefold():
            k.CloseHandle(process);raise ValueError('Follower terminal process path mismatch')
        # Restart may create the window before its original account finishes login.
        # Never apply permissions until the exact bound login is visible.
        if not re.search(r'(?<!\d)'+str(value['login'])+r'(?!\d)',text(main)):
            k.CloseHandle(process);return None
        return main,pid,process
    main,pid,process=wait_for_bound_window(bound_window)
    # SDK-attached terminals can hide their main window; identity was verified above.
    if not u.IsWindowVisible(main):u.ShowWindow(main,5)
    def options():
        for h in windows():
            owner=W.DWORD();u.GetWindowThreadProcessId(h,C.byref(owner))
            if owner.value!=pid.value or cls(h)!='#32770':continue
            kids=windows(h)
            if any(text(x)=='Allow WebRequest for listed URL:' for x in kids):return h,kids
        return None
    if not options():
        u.SetForegroundWindow(main)
        u.keybd_event(0x11,0,0,0);u.keybd_event(0x4f,0,0,0);u.keybd_event(0x4f,0,2,0);u.keybd_event(0x11,0,2,0)
        for _ in range(40):
            if options():break
            # Fresh portable profiles may open Options on another tab. Cycle
            # only this bound process's real Options dialog; never click a
            # login dialog or infer the account from a screen coordinate.
            for candidate in windows():
                owner=W.DWORD();u.GetWindowThreadProcessId(candidate,C.byref(owner))
                if owner.value==pid.value and cls(candidate)=='#32770' and text(candidate)=='Options' and any(cls(h)=='SysTabControl32' for h in windows(candidate)):
                    u.SetForegroundWindow(candidate)
                    u.keybd_event(0x11,0,0,0);u.keybd_event(0x09,0,0,0);u.keybd_event(0x09,0,2,0);u.keybd_event(0x11,0,2,0)
                    break
            time.sleep(.25)
    opened=options()
    if not opened:raise ValueError('Follower Expert Advisors options unavailable')
    dialog,kids=opened
    def button(label):
        found=[h for h in kids if cls(h)=='Button' and text(h)==label]
        if len(found)!=1:raise ValueError('Unique follower permission control required')
        return found[0]

    if source_origin is not None:
        from source_permissions_ui import configure_source
        try:return configure_source(u,k,pid.value,dialog,kids,button,cls,text,source_origin)
        finally:k.CloseHandle(process)

    algo=button('Allow algorithmic trading');python=button('Disable algorithmic trading via external Python API');dll=button('Allow DLL imports (potentially dangerous, enable only for trusted applications)')
    dll_before=u.SendMessageW(dll,0xf0,0,0)
    enabled=value['protocol']=='ea-follower-permissions-v1'
    algo_state,python_state=(1,0) if enabled else (0,1)
    try:
        if u.SendMessageW(algo,0xf0,0,0)!=algo_state:u.SendMessageW(algo,0xf5,0,0)
        if u.SendMessageW(python,0xf0,0,0)!=python_state:u.SendMessageW(python,0xf5,0,0)
        if u.SendMessageW(algo,0xf0,0,0)!=algo_state or u.SendMessageW(python,0xf0,0,0)!=python_state or u.SendMessageW(dll,0xf0,0,0)!=dll_before:raise ValueError('Follower permissions not applied')
        u.SendMessageW(button('OK'),0xf5,0,0)
        return {'permissions_applied':enabled,'permissions_revoked':not enabled,'algorithmic_trading':enabled,'external_python_trading':enabled,'dll_permission_unchanged':True,'financial_orders':0}
    finally:
        k.CloseHandle.argtypes=[W.HANDLE];k.CloseHandle(process)

if __name__=='__main__':
    try:print(json.dumps(apply(json.loads(sys.stdin.read(8193)))))
    except Exception as error:print(json.dumps({'permissions_applied':False,'error':str(error),'financial_orders':0}));raise SystemExit(1)
